import socket

import pytest

from app import addresses
from app.addresses import AddressError, clean_address, is_private_name, is_public, look_up


@pytest.mark.parametrize(
    ("typed", "cleaned"),
    [
        ("example.com", "https://example.com"),
        ("  example.com/a?b=c#d ", "https://example.com/a?b=c#d"),
        ("http://example.com", "http://example.com"),
        ("HTTPS://example.com", "https://example.com"),
        ("example.com:443/a", "https://example.com:443/a"),
        ("münchen.de", "https://münchen.de"),
        ("https://[2606:4700::1111]/", "https://[2606:4700::1111]/"),
        ("example.com/?next=http://other.com", "https://example.com/?next=http://other.com"),
    ],
)
def test_addresses_are_tidied_up(typed, cleaned):
    assert clean_address(typed) == cleaned


@pytest.mark.parametrize(
    ("typed", "reason"),
    [
        ("", "Please enter"),
        ("   ", "Please enter"),
        ("ftp://example.com", "http:// or https://"),
        ("file:///C:/secret.txt", "http:// or https://"),
        ("javascript:alert(1)", "http:// or https://"),
        ("mailto:me@example.com", "http:// or https://"),
        ("https://me:secret@example.com", "user name"),
        ("https://example.com:8080", "ports"),
        ("https://example.com:99999", "does not look like"),
        ("https://", "does not look like"),
        ("hello", "does not look like"),
        ("https://[::1", "does not look like"),
        ("two words", "spaces"),
        ("https://example.com\\@127.0.0.1", "backslashes"),
        ("https://example.com/a\nb", "spaces"),
        ("https://example.com/" + "a" * 2048, "too long"),
        ("https://example.com/\ud83d", "does not look like"),  # half an emoji
    ],
)
def test_unusable_addresses_are_explained(typed, reason):
    with pytest.raises(AddressError, match=reason):
        clean_address(typed)


def test_developers_can_allow_local_sites():
    assert clean_address("http://localhost:4200", allow_local=True) == "http://localhost:4200"


@pytest.mark.parametrize("ip", ["8.8.8.8", "1.1.1.1", "2606:4700::1111", "::ffff:8.8.8.8"])
def test_public_addresses(ip):
    assert is_public(ip)


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "127.8.8.8",
        "0.0.0.0",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "100.64.0.1",  # shared by internet providers
        "169.254.169.254",  # where cloud servers keep their passwords
        "224.0.0.1",
        "255.255.255.255",
        "::",
        "::1",
        "fe80::1",
        "fe80::1%12",
        "fc00::1",
        "fd12:3456::1",
        "ff02::1",
        "::ffff:127.0.0.1",
        "::ffff:192.168.1.1",
        "::127.0.0.1",
        "64:ff9b::7f00:1",  # 127.0.0.1 behind an IPv6 translator
        "2002:7f00:1::",  # 127.0.0.1 inside an old tunnel address
        "2001:0:1::1",
    ],
)
def test_private_addresses(ip):
    assert not is_public(ip)


@pytest.mark.parametrize("host", ["127.1", "0x7f.0.0.1", "0177.0.0.1", "2130706433", "0x7f000001"])
def test_odd_ways_to_write_a_private_address(host):
    assert [endpoint.ip for endpoint in look_up(host, 80)] == ["127.0.0.1"]
    assert is_private_name(host)


def test_a_name_with_one_private_answer_is_private(monkeypatch):
    def fake_lookup(host, port, type):
        return [(socket.AF_INET, type, 6, "", (ip, port)) for ip in ("8.8.8.8", "10.0.0.5")]

    monkeypatch.setattr(addresses.socket, "getaddrinfo", fake_lookup)
    assert is_private_name("looks-public.example")


def test_unknown_names_are_left_for_the_scan_to_report():
    assert not is_private_name("a..b")
