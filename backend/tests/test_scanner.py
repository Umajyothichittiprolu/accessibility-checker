"""Scans of small local pages, with the same code and browser as in real use."""

import json
import time

import pytest
from playwright.sync_api import Browser

from app.config import Settings
from app.rules import ALL_RULES
from app.scanner import EmergencyStop, ScanFailed, scan_page
from tests.servers import local_server, send

GOOD_PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Good page</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body { color: #222; background: #fff; font: 16px/1.5 Arial }</style></head>
<body>
  <nav><ul><li><a href="/">Home</a></li></ul></nav>
  <main>
    <h1>Opening hours</h1>
    <p>We are open every day. Read <a href="/holidays">the exceptions</a> too.</p>
    <img src="/door.png" alt="Our front door" width="200" height="100">
    <form><label for="mail">Email</label> <input id="mail" type="email">
      <button style="padding: 8px 16px">Subscribe</button></form>
  </main>
</body></html>"""

BAD_PAGE = """<!doctype html>
<html><head><title></title>
<meta name="viewport" content="width=device-width, user-scalable=no"></head>
<body>
  <h3>Too deep</h3>
  <img src="/photo.jpg" width="50" height="50">
  <p style="color: #aaa">Pale text</p>
  <input type="text">
  <button></button>
  <a href="/"></a>
  <label for="nowhere">Lost</label>
  <div tabindex="5">First</div>
  <div style="display: flex">
    <a href="/a" style="width: 15px; height: 15px; overflow: hidden">A</a>
    <a href="/b" style="width: 15px; height: 15px; overflow: hidden">B</a>
  </div>
</body></html>"""


def scan(url, **changes):
    options = {"allow_local_sites": True, "page_timeout_seconds": 15} | changes
    return scan_page(url, Settings(_env_file=None, **options), EmergencyStop())


def found_rules(page):
    return {rule.id for rule in ALL_RULES if rule.check(page.snapshot)}


def reason_for_failure(url, **changes):
    with pytest.raises(ScanFailed) as failure:
        scan(url, **changes)
    return str(failure.value)


def test_accessible_page_has_no_issues():
    with local_server({"/": GOOD_PAGE}) as site:
        page = scan(site.url)
    assert found_rules(page) == set()
    assert page.snapshot.title == "Good page"
    assert page.final_url == f"{site.url}/"
    assert page.screenshot.data.startswith(b"\xff\xd8\xff")  # the first bytes of every JPEG
    assert (page.screenshot.width, page.screenshot.height) == (1280, 800)


def test_bad_page_breaks_every_rule():
    with local_server({"/": BAD_PAGE}) as site:
        page = scan(site.url)
    assert found_rules(page) == {rule.id for rule in ALL_RULES}


def test_page_built_by_javascript():
    html = """<!doctype html><html lang="en"><title>App</title><div id="app"></div><script>
      setTimeout(() => document.querySelector('#app').innerHTML =
        '<main><h1>Built later</h1><img src="x.png" width=50 height=50></main>', 300);
    </script>"""
    with local_server({"/": html}) as site:
        page = scan(site.url)
    assert found_rules(page) == {"image-alt"}


def test_page_that_replaces_built_in_functions():
    """Some older libraries do this. It must not break the scan or change its result."""
    html = """<!doctype html><html lang="en"><title>Old</title><script>
      Array.prototype.toJSON = () => 'not a list';
      JSON.stringify = () => '{"title": "Fake", "elements": []}';
      Element.prototype.getAttribute = () => 'fake';
    </script><main><h1>Old</h1><img src="x.png" width="50" height="50"></main>"""
    with local_server({"/": html}) as site:
        page = scan(site.url)
    assert page.snapshot.title == "Old"
    assert found_rules(page) == {"image-alt"}


def test_page_with_too_many_elements():
    html = "<!doctype html><title>Big</title><script>document.write('<p>'.repeat(21000))</script>"
    with local_server({"/": html}) as site:
        assert "too many elements" in reason_for_failure(site.url)


SCRIPT_PAGE = """<!doctype html><html lang="en"><title>App</title><main id="app"></main>
<script src="/app.js"></script>"""
APP_SCRIPT = "document.querySelector('#app').innerHTML = '<h1>Built by a script</h1>'"


def broken_answers(count):
    """Answers with a script, but breaks off in the middle the first times."""
    left = [None] * count

    def answer(handler):
        if not left:
            return send(handler, APP_SCRIPT, content_type="text/javascript")
        left.pop()
        handler.send_response(200)
        handler.send_header("Content-Type", "text/javascript")
        handler.send_header("Content-Length", str(len(APP_SCRIPT)))
        handler.end_headers()
        handler.wfile.write(APP_SCRIPT[:10].encode())

    return answer


def test_page_is_loaded_again_when_a_script_is_missing():
    with local_server({"/": SCRIPT_PAGE, "/app.js": broken_answers(1)}) as site:
        page = scan(site.url)
    assert found_rules(page) == set()
    assert site.requests.count("/") == 2


def test_page_is_loaded_again_only_once():
    with local_server({"/": SCRIPT_PAGE, "/app.js": broken_answers(99)}) as site:
        page = scan(site.url)
    assert found_rules(page) == {"heading-order"}
    assert site.requests.count("/") == 2


def test_redirects_are_followed():
    def redirect(handler):
        send(handler, "", 302, Location="/new")

    with local_server({"/old": redirect, "/new": GOOD_PAGE}) as site:
        assert scan(f"{site.url}/old").final_url == f"{site.url}/new"


def test_redirect_by_script():
    script = "<script>setTimeout(() => location.href = '/new', 200)</script>"
    with local_server({"/old": script, "/new": GOOD_PAGE}) as site:
        page = scan(f"{site.url}/old")
    assert page.final_url == f"{site.url}/new"
    assert page.snapshot.title == "Good page"


def test_long_page_has_a_shortened_screenshot():
    with local_server({"/": GOOD_PAGE + '<div style="height: 9000px"></div>'}) as site:
        page = scan(site.url)
    assert page.screenshot.height == 4000
    assert len(page.screenshot.data) < 1_000_000


def test_slow_page():
    def never_answer(handler):
        time.sleep(6)

    with local_server({"/": never_answer}) as site:
        started = time.monotonic()
        assert "took too long" in reason_for_failure(site.url, page_timeout_seconds=2)
        assert time.monotonic() - started < 6


@pytest.mark.parametrize(
    "script",
    ["while (true) {}", "setTimeout(() => { while (true) {} }, 500)", "while (true) alert(1)"],
)
def test_endless_script_is_stopped(script):
    with local_server({"/": f"<h1>Trap</h1><script>{script}</script>"}) as site:
        started = time.monotonic()
        reason = reason_for_failure(site.url, page_timeout_seconds=3, examine_timeout_seconds=3)
        assert "took too long" in reason
        assert time.monotonic() - started < 12


@pytest.mark.parametrize(
    ("status", "words"),
    [(404, "does not exist"), (403, "refused"), (500, "error page"), (503, "error 503")],
)
def test_error_pages(status, words):
    with local_server({"/": lambda handler: send(handler, GOOD_PAGE, status)}) as site:
        assert words in reason_for_failure(site.url)


@pytest.mark.parametrize(
    ("content_type", "body"),
    [
        ("application/json", json.dumps({"a": 1})),
        ("text/plain", "Hello"),
        ("image/svg+xml", '<svg xmlns="http://www.w3.org/2000/svg"></svg>'),
        ("application/pdf", "%PDF-1.4"),
        ("application/octet-stream", "data"),
    ],
)
def test_things_that_are_not_web_pages(content_type, body):
    def answer(handler):
        send(handler, body, content_type=content_type)

    with local_server({"/": answer}) as site:
        assert "does not lead to a web page" in reason_for_failure(site.url)


def test_download():
    def download(handler):
        send(handler, GOOD_PAGE, content_disposition='attachment; filename="a.html"')

    with local_server({"/": download}) as site:
        assert "does not lead to a web page" in reason_for_failure(site.url)


def test_dialogs_do_not_block():
    script = "<script>alert('Hi'); confirm('Sure?'); prompt('Name?')</script>"
    with local_server({"/": GOOD_PAGE + script}) as site:
        assert found_rules(scan(site.url)) == set()


def test_popups_are_blocked():
    script = "<script>document.title = String(window.open('/popup'))</script>"
    with local_server({"/": GOOD_PAGE + script, "/popup": "Pop-up"}) as site:
        assert scan(site.url).snapshot.title == "null"
    assert "/popup" not in site.requests


def send_big_image(handler):
    send(handler, "x" * 3_000_000, content_type="image/png")


def test_page_that_loads_too_much():
    html = GOOD_PAGE + '<img src="/big" alt="">'
    with local_server({"/": html, "/big": send_big_image}) as site:
        assert "too much data" in reason_for_failure(site.url, max_page_bytes=1_000_000)


def test_website_that_is_not_there():
    with local_server() as site:
        pass  # the server has stopped, so nothing listens on its port any more
    assert "did not accept" in reason_for_failure(site.url)


def test_unknown_name():
    assert "not found" in reason_for_failure("http://does-not-exist.invalid/")


def test_stop_before_the_browser_is_ready():
    stop = EmergencyStop()
    stop.press()
    with local_server({"/": GOOD_PAGE}) as site, pytest.raises(ScanFailed):
        scan_page(site.url, Settings(_env_file=None, allow_local_sites=True), stop)


def test_browser_that_does_not_close_is_stopped(monkeypatch):
    def close(browser):
        browser.contexts[0].pages[0].evaluate("while (true) {}")  # waits for ever

    monkeypatch.setattr(Browser, "close", close)
    with local_server({"/": GOOD_PAGE}) as site:
        started = time.monotonic()
        reason = reason_for_failure(site.url, page_timeout_seconds=6, examine_timeout_seconds=0)
    assert reason == "The page took too long to load, so the scan was stopped."
    assert time.monotonic() - started < 20
