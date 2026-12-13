"""A small local proxy that all of the browser's traffic goes through.

Checking only the address somebody typed is not enough. The page can redirect, load images
from anywhere or run scripts, and a name can lead to a different IP address a second later.
So every single connection is checked here: we look up the name, refuse if any answer is
private, and connect to exactly the IP address we checked.
"""

import http.client
import logging
import select
import socket
import socketserver
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit

from app.addresses import ALLOWED_PORTS, Endpoint, is_public, look_up

log = logging.getLogger(__name__)

CONNECT_TIMEOUT = 10
IDLE_TIMEOUT = 30
CHUNK = 64 * 1024

# These headers are about one connection and must not be passed on to the next.
CONNECTION_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "proxy-connection",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}

# Reasons why a connection was refused.
PRIVATE = "private"
OTHER_PORT = "other port"
NOT_FOUND = "not found"
UNREACHABLE = "unreachable"


class Refused(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def open_connection(endpoint: Endpoint) -> socket.socket:
    connection = socket.socket(endpoint.family, socket.SOCK_STREAM)
    try:
        connection.settimeout(CONNECT_TIMEOUT)
        connection.connect(endpoint.socket_address)
    except OSError:
        connection.close()
        raise
    connection.settimeout(IDLE_TIMEOUT)
    return connection


class FilteringProxy(socketserver.ThreadingTCPServer):
    """One proxy per scan, so it can also count how much that scan loads."""

    daemon_threads = True
    # Do not wait for threads that are still passing on data when the scan is over.
    block_on_close = False
    # How many connections may wait to be accepted. The default is 5, but a new browser opens
    # many at once; the others would fail, and the page would miss its scripts or styles.
    request_queue_size = 128

    def __init__(self, allow_local: bool, max_bytes: int):
        super().__init__(("127.0.0.1", 0), ProxyHandler)  # port 0: any free port
        self.allow_local = allow_local
        self.max_bytes = max_bytes
        self.transferred_bytes = 0
        self.refusals: dict[tuple[str, int], str] = {}
        self.open_sockets: set[socket.socket] = set()
        self.is_closed = False
        self.lock = threading.Lock()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"

    @property
    def is_over_limit(self) -> bool:
        return self.transferred_bytes > self.max_bytes

    def count(self, size: int) -> None:
        with self.lock:
            self.transferred_bytes += size

    def connect(self, host: str, port: int) -> socket.socket:
        """Connect to a public address, or raise Refused."""
        try:
            return self._connect(host, port)
        except Refused as refusal:
            self.refusals[(host, port)] = refusal.reason
            raise

    def _connect(self, host: str, port: int) -> socket.socket:
        if not self.allow_local and port not in ALLOWED_PORTS:
            raise Refused(OTHER_PORT)
        try:
            endpoints = look_up(host, port)
        except OSError:
            raise Refused(NOT_FOUND) from None
        # One private answer is enough to refuse: it would be easy to mix it with public ones.
        if not self.allow_local and not all(is_public(endpoint.ip) for endpoint in endpoints):
            raise Refused(PRIVATE)
        for endpoint in endpoints:
            if self.is_closed:
                break
            try:
                return open_connection(endpoint)
            except OSError:
                continue
        raise Refused(UNREACHABLE)

    @contextmanager
    def connected(self, host: str, port: int) -> Iterator[socket.socket]:
        with self.connect(host, port) as connection:
            self.open_sockets.add(connection)
            try:
                if self.is_closed:  # the scan ended while we were connecting
                    raise Refused(UNREACHABLE)
                yield connection
            finally:
                self.open_sockets.discard(connection)

    def hang_up(self) -> None:
        """End all connections, so that a slow website cannot keep threads busy after the scan."""
        self.is_closed = True
        for connection in list(self.open_sockets):
            # shutdown also wakes up a thread that is waiting for data; close alone does not.
            with suppress(OSError):
                connection.shutdown(socket.SHUT_RDWR)

    def handle_error(self, request, client_address) -> None:
        # Connections break all the time when a page is closed; that is not worth a warning.
        log.debug("Proxy connection ended early", exc_info=True)


class ProxyHandler(BaseHTTPRequestHandler):
    """Handles one connection from the browser."""

    server: FilteringProxy
    timeout = IDLE_TIMEOUT

    def do_CONNECT(self) -> None:
        """https:// and WebSockets: the browser asks for a tunnel and encrypts it itself."""
        try:
            parts = urlsplit(f"//{self.path}")
            host, port = parts.hostname or "", parts.port or 443
            with self.server.connected(host, port) as remote:
                self.send_response_only(200, "Connection established")
                self.end_headers()
                self.pass_on_both_ways(remote)
        except Refused as refusal:
            self.refuse(refusal.reason)
        except ValueError:
            self.refuse("bad address")

    def pass_on_both_ways(self, remote: socket.socket) -> None:
        other_end = {self.connection: remote, remote: self.connection}
        while not self.server.is_over_limit:
            readable, _, _ = select.select(list(other_end), [], [], IDLE_TIMEOUT)
            if not readable:
                return
            for source in readable:
                data = source.recv(CHUNK)
                if not data:
                    return
                self.server.count(len(data))
                other_end[source].sendall(data)

    def forward_request(self) -> None:
        """Plain http:// requests: we repeat the request and pass the answer back."""
        try:
            parts = urlsplit(self.path)
            if parts.scheme != "http" or not parts.hostname:
                return self.refuse("bad address")
            with self.server.connected(parts.hostname, parts.port or 80) as remote:
                self.exchange(remote, parts)
        except Refused as refusal:
            self.refuse(refusal.reason)
        except (ValueError, http.client.HTTPException):
            self.refuse("bad answer")

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = forward_request

    def exchange(self, remote: socket.socket, parts) -> None:
        # What the page sends counts as well. Check it first, because we keep it in memory.
        body_length = int(self.headers.get("Content-Length", 0))
        if body_length < 0:
            return self.refuse("bad request")
        self.server.count(body_length)
        if self.server.is_over_limit:
            return self.refuse("too much data")

        path = parts.path or "/"
        if parts.query:
            path += f"?{parts.query}"

        request = http.client.HTTPConnection(parts.hostname, parts.port or 80)
        request.sock = remote  # already connected, so http.client will not look up the name
        request.putrequest(self.command, path, skip_host=True, skip_accept_encoding=True)
        request.putheader("Host", parts.netloc)
        for name, value in self.headers.items():
            if name.lower() not in CONNECTION_HEADERS | {"host"}:
                request.putheader(name, value)
        request.putheader("Connection", "close")
        body = self.rfile.read(body_length)
        request.endheaders(body)

        response = request.getresponse()
        self.send_response_only(response.status, response.reason)
        dropped = CONNECTION_HEADERS | ({"content-length"} if response.chunked else set())
        for name, value in response.getheaders():
            if name.lower() not in dropped:
                self.send_header(name, value)
        self.send_header("Connection", "close")
        self.end_headers()
        while data := response.read1(CHUNK):
            self.server.count(len(data))
            if self.server.is_over_limit:
                return
            self.wfile.write(data)

    def refuse(self, reason: str) -> None:
        self.send_response_only(403, "Refused by proxy")
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def log_message(self, *args) -> None:
        """Keep the addresses that people scan out of the log."""


@contextmanager
def running_proxy(allow_local: bool, max_bytes: int) -> Iterator[FilteringProxy]:
    proxy = FilteringProxy(allow_local, max_bytes)
    thread = threading.Thread(target=proxy.serve_forever, args=(0.1,), daemon=True)
    thread.start()
    try:
        yield proxy
    finally:
        proxy.shutdown()
        proxy.server_close()
        proxy.hang_up()
