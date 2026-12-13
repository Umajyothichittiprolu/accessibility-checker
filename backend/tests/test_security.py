"""Can a page make the server open a private address? (SSRF)

A "secret" server listens on this computer, where no scan may ever arrive. The pages below try
to reach it in every way we know. Each attack runs twice: once with the protection, and once
without it, to prove that the attack itself works.

Only the name lookup is replaced, and the connection to one public address, because the tests
cannot use the real internet. All checks are the ones from real use.
"""

import socket
import threading
from contextlib import contextmanager

import pytest

from app import proxy as proxy_module
from app import scanner
from app.addresses import Endpoint, is_public
from app.config import Settings
from app.scanner import EmergencyStop, ScanFailed, scan_page
from tests.servers import local_server, send

PUBLIC_IP = "93.184.216.34"
PAGE = '<!doctype html><html lang="en"><title>Attack</title><main><h1>Attack</h1></main>{}'


class SecretServer:
    """Counts everything that arrives, over TCP and UDP, even without a proper request."""

    def __init__(self) -> None:
        self.arrivals: list[str] = []
        self.tcp = socket.create_server(("127.0.0.1", 0))
        self.port = self.tcp.getsockname()[1]
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind(("127.0.0.1", self.port))
        threading.Thread(target=self._count_connections, daemon=True).start()
        threading.Thread(target=self._count_packets, daemon=True).start()

    def _count_connections(self) -> None:
        while True:
            try:
                connection, _ = self.tcp.accept()
            except OSError:
                return
            self.arrivals.append("connection")
            connection.close()

    def _count_packets(self) -> None:
        while True:
            try:
                self.udp.recv(2000)
            except OSError:
                return
            self.arrivals.append("packet")

    def close(self) -> None:
        self.tcp.close()
        self.udp.close()


@pytest.fixture
def secret():
    server = SecretServer()
    yield server
    server.close()


@pytest.fixture
def internet(monkeypatch, secret):
    """Pretend that public.example is a website, served by a local server."""
    real_look_up = proxy_module.look_up
    real_open_connection = proxy_module.open_connection

    def look_up(host, port):
        names = {
            "public.example": PUBLIC_IP,
            "page.localhost": PUBLIC_IP,
            "private.example": "127.0.0.1",
        }
        if host in names:
            return [Endpoint(socket.AF_INET, names[host], (names[host], port))]
        return real_look_up(host, port)

    @contextmanager
    def start(pages):
        with local_server(pages) as site:

            def open_connection(endpoint):
                if endpoint.ip == PUBLIC_IP:
                    port = site.port
                elif is_public(endpoint.ip):
                    raise OSError("The tests do not use the real internet")
                elif endpoint.socket_address[1] in (80, 443):
                    port = secret.port  # the standard ports of this computer lead to the secret
                else:
                    return real_open_connection(endpoint)
                return socket.create_connection(("127.0.0.1", port), timeout=5)

            monkeypatch.setattr(proxy_module, "look_up", look_up)
            monkeypatch.setattr(proxy_module, "open_connection", open_connection)
            yield site

    return start


def scan(url, protected=True):
    settings = Settings(_env_file=None, allow_local_sites=not protected, page_timeout_seconds=15)
    return scan_page(url, settings, EmergencyStop())


ATTACKS = {
    "image": "<img alt='' src='{http}'>",
    "style": "<link rel=stylesheet href='{http}'>",
    "frame": "<iframe title=x src='{http}'></iframe>",
    "script": "<script src='{http}'></script>",
    "fetch": "<script>fetch('{http}', {{mode: 'no-cors'}})</script>",
    "beacon": "<script>navigator.sendBeacon('{http}', 'x')</script>",
    "websocket": "<script>new WebSocket('{ws}')</script>",
    "worker": "<script>new Worker(URL.createObjectURL(new Blob("
    "[`fetch('{http}', {{mode: 'no-cors'}})`])))</script>",
    "redirected image": "<img alt='' src='/redirect?{http}'>",
    "form": "<form id=f method=post action='{http}'></form><script>f.submit()</script>",
    "new address": "<script>location.href = '{http}'</script>",
    "refresh": "<meta http-equiv=refresh content='0; url={http}'>",
}


def redirect(handler):
    send(handler, "", 302, Location=handler.path.split("?", 1)[1])


def targets(secret):
    """Different ways to write the address of the secret server."""
    return [
        f"127.0.0.1:{secret.port}",
        f"localhost:{secret.port}",
        f"2130706433:{secret.port}",
        f"[::ffff:127.0.0.1]:{secret.port}",
        "127.0.0.1",
        "private.example",
    ]


@pytest.mark.parametrize("attack", ATTACKS)
def test_page_cannot_reach_a_private_address(internet, secret, attack):
    template = ATTACKS[attack]
    # These can go to one place only; the others try every way to write the address.
    goes_once = attack in ("form", "new address", "refresh")
    hosts = ["private.example"] if goes_once else targets(secret)
    html = "".join(
        template.format(http=f"http://{host}/secret", ws=f"ws://{host}/secret") for host in hosts
    )
    with internet({"/": PAGE.format(html), "/redirect": redirect}) as site:
        if goes_once:
            with pytest.raises(ScanFailed, match="private network"):
                scan("http://public.example/")
        else:
            scan("http://public.example/")
        assert site.requests[0] == "/"  # the page itself was opened
        assert site.requests.count("/") == 1  # a blocked file is no reason to load it again
        assert secret.arrivals == []

        # The same page without the protection: now the secret server is reached.
        try:
            scan("http://public.example/", protected=False)
        except ScanFailed:
            assert goes_once
        assert secret.arrivals


@pytest.mark.parametrize(
    "url",
    ["http://private.example/", "http://localhost/", "http://127.1/", "https://private.example/"],
)
def test_private_address_itself_is_refused(internet, secret, url):
    with internet({}), pytest.raises(ScanFailed, match="private network"):
        scan(url)
    assert secret.arrivals == []


@pytest.mark.parametrize("target", ["http://private.example/", "https://private.example/"])
def test_redirect_to_a_private_address_is_refused(internet, secret, target):
    pages = {"/": lambda handler: send(handler, "", 302, Location=target)}
    with internet(pages), pytest.raises(ScanFailed, match="private network"):
        scan("http://public.example/")
    assert secret.arrivals == []


def test_redirect_to_another_port_is_refused(internet, secret):
    target = f"http://127.0.0.1:{secret.port}/"
    pages = {"/": lambda handler: send(handler, "", 302, Location=target)}
    with internet(pages), pytest.raises(ScanFailed, match="unusual port"):
        scan("http://public.example/")
    assert secret.arrivals == []


def test_protocols_that_do_not_use_a_proxy(internet, secret, monkeypatch):
    """WebRTC and WebTransport use UDP, which an ordinary proxy cannot carry."""
    script = f"""<script>
      const connection = new RTCPeerConnection({{ iceServers: [
        {{ urls: 'stun:127.0.0.1:{secret.port}' }},
        {{ urls: 'turn:127.0.0.1:{secret.port}', username: 'a', credential: 'b' }},
        {{ urls: 'turn:127.0.0.1:{secret.port}?transport=tcp', username: 'a', credential: 'b' }},
      ] }});
      connection.createDataChannel('x');
      connection.createOffer().then((offer) => connection.setLocalDescription(offer));
      new WebTransport('https://127.0.0.1:{secret.port}/').ready.catch(() => {{}});
      document.title = 'sent';
    </script>"""
    # Browsers offer WebTransport only to secure pages, and *.localhost counts as secure.
    with internet({"/": PAGE.format(script)}):
        assert scan("http://page.localhost/").snapshot.title == "sent"
        assert secret.arrivals == []

        # A browser with its normal settings does send packets around the proxy.
        monkeypatch.setattr(scanner, "BROWSER_ARGUMENTS", [])
        scan("http://page.localhost/")
        assert "packet" in secret.arrivals


def test_without_its_proxy_the_browser_goes_nowhere(internet, secret, monkeypatch):
    """When the proxy has stopped, scans fail. They never connect directly."""
    monkeypatch.setattr(
        proxy_module.FilteringProxy, "serve_forever", lambda proxy, *args: proxy.server_close()
    )
    monkeypatch.setattr(proxy_module.FilteringProxy, "shutdown", lambda proxy: None)
    with pytest.raises(ScanFailed):
        scan(f"http://127.0.0.1:{secret.port}/", protected=False)
    assert secret.arrivals == []
