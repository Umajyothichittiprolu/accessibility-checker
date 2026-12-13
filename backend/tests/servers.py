"""Small web servers on this computer that play the role of the internet in the tests."""

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

Answer = Callable[[BaseHTTPRequestHandler], None]


class LocalServer:
    def __init__(self, server: ThreadingHTTPServer, requests: list[str]):
        self.port = server.server_port
        self.url = f"http://127.0.0.1:{self.port}"
        self.requests = requests  # the path of every request that arrived


def send(
    handler: BaseHTTPRequestHandler, body: str | bytes, status: int = 200, **headers: str
) -> None:
    data = body.encode() if isinstance(body, str) else body
    headers.setdefault("content_type", "text/html; charset=utf-8")
    handler.send_response(status)
    for name, value in headers.items():
        handler.send_header(name.replace("_", "-"), value)
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


@contextmanager
def local_server(pages: dict[str, str | Answer] | None = None) -> Iterator[LocalServer]:
    """Serve these pages. A page is HTML text, or a function that sends its own answer."""
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def answer(self) -> None:
            requests.append(self.path)
            page = (pages or {}).get(self.path.split("?")[0])
            if page is None:
                send(self, "Not found", 404)
            elif callable(page):
                page(self)
            else:
                send(self, page)

        do_GET = do_HEAD = do_POST = do_OPTIONS = do_CONNECT = answer

        def log_message(self, *args) -> None:
            pass

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        block_on_close = False

        def handle_error(self, request, client_address) -> None:
            pass  # browsers drop connections all the time

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield LocalServer(server, requests)
    finally:
        server.shutdown()
        server.server_close()
