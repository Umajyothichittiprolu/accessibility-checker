"""The filtering proxy on its own, without a browser."""

import http.client
import socket
import threading
import time

import pytest

from app import proxy as proxy_module
from app.addresses import Endpoint
from app.proxy import FilteringProxy, running_proxy
from tests.servers import local_server, send

MANY_BYTES = 10_000_000


def ask(proxy, url, method="GET", body=None, headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", proxy.server_address[1], timeout=10)
    connection.request(method, url, body=body, headers=headers or {})
    response = connection.getresponse()
    return response.status, response.read()


def tunnel(proxy, target):
    connection = socket.create_connection(proxy.server_address, timeout=10)
    connection.sendall(f"CONNECT {target} HTTP/1.1\r\n\r\n".encode())
    return connection, connection.recv(1000).decode()


def test_passes_on_requests_and_answers():
    def echo(handler):
        body = handler.rfile.read(int(handler.headers["Content-Length"]))
        assert handler.headers["Proxy-Connection"] is None
        send(handler, body + handler.headers["X-Test"].encode(), 201)

    with local_server({"/echo": echo}) as site, running_proxy(True, MANY_BYTES) as proxy:
        headers = {"X-Test": "!", "Proxy-Connection": "keep-alive"}
        assert ask(proxy, f"{site.url}/echo?a=1", "POST", b"hello", headers) == (201, b"hello!")
        assert site.requests == ["/echo?a=1"]
        assert proxy.transferred_bytes == 5 + 6  # both what was sent and the answer


def test_tunnel_passes_on_both_ways():
    with local_server({"/": "Hi"}) as site, running_proxy(True, MANY_BYTES) as proxy:
        connection, answer = tunnel(proxy, f"127.0.0.1:{site.port}")
        assert answer.startswith("HTTP/1.0 200")
        connection.sendall(b"GET / HTTP/1.0\r\n\r\n")
        received = b""
        while data := connection.recv(1000):
            received += data
        connection.close()
        assert received.endswith(b"Hi")


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1", "localhost", "127.1", "2130706433", "0.0.0.0", "[::1]", "[::ffff:127.0.0.1]"],
)
def test_private_hosts_are_refused(host, monkeypatch):
    def must_not_connect(endpoint):
        raise AssertionError(f"Connected to {endpoint}")

    monkeypatch.setattr(proxy_module, "open_connection", must_not_connect)
    with running_proxy(False, MANY_BYTES) as proxy:
        assert ask(proxy, f"http://{host}/")[0] == 403
        connection, answer = tunnel(proxy, f"{host}:443")
        connection.close()
        assert "403" in answer
        assert set(proxy.refusals.values()) == {"private"}


def test_a_name_that_leads_to_a_private_address_is_refused(monkeypatch):
    answers = [Endpoint(socket.AF_INET, ip, (ip, 80)) for ip in ("93.184.216.34", "127.0.0.1")]
    monkeypatch.setattr(proxy_module, "look_up", lambda host, port: answers)
    with running_proxy(False, MANY_BYTES) as proxy:
        assert ask(proxy, "http://looks-public.example/")[0] == 403
        assert proxy.refusals == {("looks-public.example", 80): "private"}


def test_connects_to_exactly_the_address_it_checked(monkeypatch):
    """A second lookup could give another answer, so there must be only one."""
    lookups, connections = [], []

    def look_up(host, port):
        lookups.append(host)
        return [Endpoint(socket.AF_INET, "93.184.216.34", ("93.184.216.34", port))]

    def open_connection(endpoint):
        connections.append(endpoint.socket_address)
        raise OSError

    monkeypatch.setattr(proxy_module, "look_up", look_up)
    monkeypatch.setattr(proxy_module, "open_connection", open_connection)
    with running_proxy(False, MANY_BYTES) as proxy:
        ask(proxy, "http://public.example/")
    assert lookups == ["public.example"]
    assert connections == [("93.184.216.34", 80)]


def test_other_ports_are_refused():
    with running_proxy(False, MANY_BYTES) as proxy:
        assert ask(proxy, "http://93.184.216.34:22/")[0] == 403
        assert proxy.refusals == {("93.184.216.34", 22): "other port"}


@pytest.mark.parametrize("url", ["/", "ftp://example.com/", "http://"])
def test_strange_requests_are_refused(url):
    with running_proxy(False, MANY_BYTES) as proxy:
        assert ask(proxy, url)[0] == 403


def test_unknown_name():
    with running_proxy(False, MANY_BYTES) as proxy:
        ask(proxy, "http://does-not-exist.invalid/")
        assert proxy.refusals == {("does-not-exist.invalid", 80): "not found"}


def test_stops_when_too_much_is_loaded():
    with local_server({"/big": "x" * 500_000}) as site, running_proxy(True, 100_000) as proxy:
        with pytest.raises(http.client.IncompleteRead):
            ask(proxy, f"{site.url}/big")
        assert proxy.is_over_limit
        assert ask(proxy, f"{site.url}/big")[0] == 403
        assert len(site.requests) == 1


def test_stops_when_too_much_is_sent():
    """The body is kept in memory for a moment, so a huge one must be refused at once."""
    with local_server() as site, running_proxy(True, 100_000) as proxy:
        assert ask(proxy, site.url, "POST", headers={"Content-Length": "999999999"})[0] == 403
        assert proxy.is_over_limit
        assert site.requests == []


def test_negative_length_is_refused():
    with local_server() as site, running_proxy(True, MANY_BYTES) as proxy:
        assert ask(proxy, site.url, "POST", headers={"Content-Length": "-1"})[0] == 403


def test_answer_in_chunks_has_no_second_length():
    def answer(handler):
        handler.send_response(200)
        handler.send_header("Transfer-Encoding", "chunked")
        handler.send_header("Content-Length", "1")  # wrong, and browsers ignore it here
        handler.end_headers()
        handler.wfile.write(b"5\r\nhello\r\n0\r\n\r\n")

    with local_server({"/": answer}) as site, running_proxy(True, MANY_BYTES) as proxy:
        assert ask(proxy, f"{site.url}/") == (200, b"hello")


def test_endless_answer_ends_with_the_scan():
    """A website that sends one byte now and then must not keep a thread busy for ever."""
    ended = threading.Event()

    def drip(handler):
        handler.wfile.write(b"HTTP/1.1 200 OK\r\nX-Endless: ")
        try:
            while True:
                handler.wfile.write(b"a")
                time.sleep(0.05)
        except OSError:
            ended.set()

    with local_server({"/": drip}) as site, running_proxy(True, MANY_BYTES) as proxy:
        connection = socket.create_connection(proxy.server_address, timeout=5)
        connection.sendall(f"GET {site.url}/ HTTP/1.1\r\n\r\n".encode())
        while not site.requests:
            time.sleep(0.05)
        connection.close()
        assert not ended.wait(0.5)
        proxy.hang_up()
        assert ended.wait(5)


def test_many_connections_at_once_can_wait():
    """A new browser opens dozens of connections before the proxy has accepted the first."""
    proxy = FilteringProxy(allow_local=False, max_bytes=MANY_BYTES)  # not accepting yet
    connections = []
    try:
        for _ in range(60):
            connections.append(socket.create_connection(proxy.server_address, timeout=5))
    finally:
        for connection in connections:
            connection.close()
        proxy.server_close()
    assert len(connections) == 60
