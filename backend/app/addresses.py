"""Deciding which web addresses may be visited.

Strangers choose the addresses, so without these checks the server could be tricked into
opening private ones, such as a router's control page. This attack is called SSRF.
"""

import ipaddress
import re
import socket
from contextlib import suppress
from typing import NamedTuple
from urllib.parse import urlsplit

MAX_LENGTH = 2048
ALLOWED_PORTS = (80, 443)

PRIVATE_ADDRESS = "This address belongs to a private network, so it cannot be checked."


class AddressError(Exception):
    """The address cannot be used. The message is written for the person who typed it."""


class Endpoint(NamedTuple):
    """One answer of a name lookup, ready to connect to."""

    family: int
    ip: str
    socket_address: tuple


def clean_address(text: str, allow_local: bool = False) -> str:
    """Tidy up what someone typed and check its form. Names are not looked up here."""
    address = text.strip()
    if not address:
        raise AddressError("Please enter a web address.")
    if len(address) > MAX_LENGTH:
        raise AddressError(f"This address is too long. The limit is {MAX_LENGTH:,} characters.")
    if re.search(r"[\s\\\x00-\x1f\x7f]", address):
        raise AddressError("A web address cannot contain spaces or backslashes.")

    if not re.match(r"[a-z][a-z0-9+.-]*://", address, re.IGNORECASE):
        # "mailto:me@example.com" has a scheme, but in "example.com:443" the colon starts a port.
        if re.match(r"[a-z][a-z0-9+.-]*:(?!\d)", address, re.IGNORECASE):
            raise AddressError("Only addresses that start with http:// or https:// can be checked.")
        address = f"https://{address}"

    not_valid = AddressError(
        "This does not look like a web address. Try something like example.com"
    )
    try:
        address.encode()  # fails for broken characters that cannot be stored or sent
        parts = urlsplit(address)
        host, port = parts.hostname, parts.port
    except ValueError:
        raise not_valid from None
    if parts.scheme not in ("http", "https"):
        raise AddressError("Only addresses that start with http:// or https:// can be checked.")
    if "@" in parts.netloc:
        raise AddressError("Please leave out the user name and password.")
    if not host or not (allow_local or "." in host or ":" in host):
        raise not_valid
    if port is not None and port not in ALLOWED_PORTS and not allow_local:
        raise AddressError("Only the standard ports 80 and 443 can be checked.")
    return parts.geturl()


def is_public(ip: str) -> bool:
    """Can everyone on the internet reach this IP address?"""
    address = ipaddress.ip_address(ip)
    if address.version == 6:
        if address.ipv4_mapped:  # ::ffff:127.0.0.1 is 127.0.0.1 in another form
            return is_public(str(address.ipv4_mapped))
        # 2000::/3 is the public part of IPv6. 2002::/16 can hide a private IPv4 address.
        in_public_range = address in ipaddress.ip_network("2000::/3")
        if not in_public_range or address in ipaddress.ip_network("2002::/16"):
            return False
    return address.is_global and not address.is_multicast and not address.is_reserved


def look_up(host: str, port: int) -> list[Endpoint]:
    """Ask the system for the IP addresses of a name. Raises OSError when there are none."""
    # 127.0.0.1 can also be written as 127.1, 0x7f.1 or 2130706433. Browsers accept all
    # of these, so turn them into the usual form first. Normal names stay as they are.
    with suppress(OSError, UnicodeError):
        host = socket.inet_ntoa(socket.inet_aton(host.rstrip(".")))
    try:
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except UnicodeError as error:  # a name that can never exist, such as "a..b"
        raise OSError("The name is not valid") from error
    return [Endpoint(family, address[0], address) for family, _, _, _, address in answers]


def is_private_name(host: str, port: int = 443) -> bool:
    """Does any answer for this name lead to a private network? Unknown names do not."""
    try:
        return not all(is_public(endpoint.ip) for endpoint in look_up(host, port))
    except OSError:
        return False
