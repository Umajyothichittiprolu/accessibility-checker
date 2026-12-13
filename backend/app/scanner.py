"""Opens a page in Edge and collects what the rules need: the facts and a screenshot.

This uses Playwright's synchronous API, so it blocks and has to run in a thread of its own.
"""

import logging
import os
import signal
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from urllib.parse import urlsplit

from playwright.sync_api import Browser, Page, Response, sync_playwright
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from app import proxy as filter_proxy
from app.config import Settings
from app.proxy import FilteringProxy, running_proxy
from app.snapshot import SNAPSHOT_SCRIPT, Snapshot

log = logging.getLogger(__name__)

WIDTH = 1280
VIEWPORT_HEIGHT = 800
MAX_SCREENSHOT_HEIGHT = 4000
MAX_SCREENSHOT_BYTES = 1_000_000
MAX_FACTS_LENGTH = 30_000_000  # characters; an ordinary page needs less than one million
SETTLING_TIME = 1000  # milliseconds
PAGE_TYPES = ("text/html", "application/xhtml+xml")

BROWSER_ARGUMENTS = [
    # These two ways of talking to the internet could go around the proxy.
    "--disable-quic",
    "--webrtc-ip-handling-policy=disable_non_proxied_udp",
    # The browser itself must not look up any name; only the proxy does.
    "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1",
]

# Scroll down and back, because many pages load or show parts only when they come into view.
SCROLL_THROUGH = """async () => {
  const bottom = Math.min(document.documentElement.scrollHeight, 12000);
  for (let y = 0; y < bottom; y += 800) {
    window.scrollTo({ top: y, behavior: 'instant' });
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  window.scrollTo({ top: 0, behavior: 'instant' });
}"""

# Edge prepares the whole page for a picture of its top, which takes very long on some pages.
# Hiding what lies below the picture keeps its place in the layout, but nobody has to draw it.
HIDE_BELOW_PICTURE = """(pictureHeight) => {
  function hideIn(parent) {
    for (const element of parent.children) {
      const { top, bottom } = element.getBoundingClientRect();
      if (top > pictureHeight) element.style.setProperty('visibility', 'hidden', 'important');
      else if (bottom > pictureHeight) hideIn(element);
    }
  }
  hideIn(document.body);
}"""

# How the browser says that the page we were working with was replaced by another one.
PAGE_HAS_MOVED_ON = (
    "Execution context was destroyed",
    "Cannot find context",
    "No frame for given id",
)

TOOK_TOO_LONG = "The page took too long to load, so the scan was stopped."
TOO_MANY_ELEMENTS = "This page has too many elements for one scan."
TOO_LARGE = "This page loads too much data for one scan."
NOT_A_PAGE = "This address does not lead to a web page, but to a file or something else."
# Trying again cannot help when the proxy refused for one of these reasons.
LASTING_REFUSALS = (filter_proxy.PRIVATE, filter_proxy.OTHER_PORT, filter_proxy.NOT_FOUND)
REFUSALS = {
    filter_proxy.PRIVATE: (
        "The page leads to an address in a private network. It was blocked for safety."
    ),
    filter_proxy.OTHER_PORT: (
        "The page leads to an unusual port. Only the standard ports 80 and 443 can be checked."
    ),
    filter_proxy.NOT_FOUND: "This address was not found. Please check the spelling.",
    filter_proxy.UNREACHABLE: "The website did not accept the connection.",
}


class ScanFailed(Exception):
    """The page cannot be checked. The message is written for the person who asked for it."""


@dataclass(frozen=True)
class Screenshot:
    data: bytes
    width: int
    height: int


@dataclass(frozen=True)
class ScannedPage:
    final_url: str
    snapshot: Snapshot
    screenshot: Screenshot | None


class EmergencyStop:
    """Ends the browser from outside.

    A page with an endless loop freezes the browser, and our thread then waits for ever.
    Ending the Edge process is the only sure way out; the waiting call fails and we go on.
    """

    def __init__(self) -> None:
        self.was_used = False
        self._process_id: int | None = None
        self._lock = threading.Lock()

    def watch(self, browser: Browser) -> None:
        session = browser.new_browser_cdp_session()
        processes = session.send("SystemInfo.getProcessInfo")["processInfo"]
        with self._lock:
            self._process_id = next(item["id"] for item in processes if item["type"] == "browser")
        if self.was_used:  # somebody pressed it while the browser was starting
            self.press()

    def forget(self) -> None:
        with self._lock:
            self._process_id = None

    def press(self) -> None:
        with self._lock:
            self.was_used = True
            if self._process_id is not None:
                os.kill(self._process_id, signal.SIGTERM)
                self._process_id = None


def scan_page(url: str, settings: Settings, stop: EmergencyStop) -> ScannedPage:
    """Open the page and examine it. Raises ScanFailed with a friendly reason."""
    seconds = settings.page_timeout_seconds + settings.examine_timeout_seconds
    timer = threading.Timer(seconds, stop.press)
    with running_proxy(settings.allow_local_sites, settings.max_page_bytes) as proxy:
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    channel="msedge",
                    headless=True,
                    chromium_sandbox=True,
                    args=BROWSER_ARGUMENTS,
                    # Playwright normally allows pop-ups; we want the browser to block them.
                    ignore_default_args=["--disable-popup-blocking"],
                    # Browsers skip the proxy for localhost unless "<-loopback>" forbids it.
                    proxy={"server": proxy.url, "bypass": "<-loopback>"},
                )
                try:
                    stop.watch(browser)
                    timer.start()
                    return examine(browser, url, proxy, settings)
                finally:
                    try:
                        # The timer still runs, in case the browser does not want to close.
                        browser.close()
                    finally:
                        timer.cancel()
                        stop.forget()
        except PlaywrightError as error:
            if stop.was_used:
                raise ScanFailed(TOOK_TOO_LONG) from None
            log.warning("The browser stopped the scan: %s", error)
            raise ScanFailed("The browser could not open this page.") from error


def examine(browser: Browser, url: str, proxy: FilteringProxy, settings: Settings) -> ScannedPage:
    # A context is like a new private window: no cookies, history or stored data.
    context = browser.new_context(
        viewport={"width": WIDTH, "height": VIEWPORT_HEIGHT},
        accept_downloads=False,
        service_workers="block",
        reduced_motion="reduce",
    )
    page = context.new_page()
    context.on("page", lambda popup: popup.close())
    visit = Visit(page, proxy)

    visit.open(url, settings.page_timeout_seconds)
    snapshot = take_snapshot(page, visit)
    visit.check()
    if urlsplit(page.url).scheme not in ("http", "https"):
        raise ScanFailed(NOT_A_PAGE)
    return ScannedPage(page.url, snapshot, take_screenshot(page))


class Visit:
    """Follows the page through its redirects and knows why it could not be opened."""

    def __init__(self, page: Page, proxy: FilteringProxy):
        self.page = page
        self.proxy = proxy
        self.last_url = ""
        self.last_response: Response | None = None
        page.on("request", self._remember_request)
        page.on("response", self._remember_response)
        self.has_missing_files = False
        page.on("requestfailed", self._notice_missing_file)

    def _is_whole_page(self, request) -> bool:
        return request.is_navigation_request() and request.frame == self.page.main_frame

    def _remember_request(self, request) -> None:
        if self._is_whole_page(request):
            self.last_url = request.url
            self.last_response = None

    def _remember_response(self, response: Response) -> None:
        if self._is_whole_page(response.request):
            self.last_response = response

    def _notice_missing_file(self, request) -> None:
        """Without its scripts and styles a page looks wrong, and so would our report."""
        was_cancelled = "ERR_ABORTED" in (request.failure or "")
        was_blocked = self._refusal_of(request.url) in LASTING_REFUSALS
        if request.resource_type in ("script", "stylesheet"):
            self.has_missing_files |= not was_cancelled and not was_blocked

    def _refusal_of(self, url: str) -> str | None:
        parts = urlsplit(url)
        port = parts.port or (443 if parts.scheme == "https" else 80)
        return self.proxy.refusals.get((parts.hostname, port))

    def open(self, url: str, timeout_seconds: float) -> None:
        started = time.monotonic()
        self._load(lambda limit: self.page.goto(url, timeout=limit), timeout_seconds)
        time_left = timeout_seconds - (time.monotonic() - started)
        # Loading once more often helps. Do not risk a good result when time is running out.
        if self.has_missing_files and time_left > timeout_seconds / 2:
            self._load(lambda limit: self.page.reload(timeout=limit), time_left)

    def _load(self, load: Callable[[float], object], timeout_seconds: float) -> None:
        try:
            load(timeout_seconds * 1000)
            self.page.wait_for_timeout(SETTLING_TIME)
        except PlaywrightTimeout:
            self.check()
            raise ScanFailed(TOOK_TOO_LONG) from None
        except PlaywrightError as error:
            self.check()
            raise ScanFailed(explain(str(error))) from error
        self.check()

    def check(self) -> None:
        """Raise ScanFailed when the page we are on now is not a normal page."""
        if self.proxy.is_over_limit:
            raise ScanFailed(TOO_LARGE)
        reason = self._refusal_of(self.last_url)
        # A site may have several connections; only a missing answer means it was refused.
        was_answered = self.last_response is not None and self.last_response.status != 403
        if reason and not was_answered:
            raise ScanFailed(REFUSALS[reason])
        if self.last_response is not None and self.last_response.status >= 400:
            raise ScanFailed(explain_status(self.last_response.status))


def explain(error: str) -> str:
    """Turn the browser's technical message into one that everybody understands."""
    if "ERR_ABORTED" in error or "Download is starting" in error:
        return NOT_A_PAGE
    if "ERR_CERT" in error or "ERR_SSL" in error:
        return "The website has a problem with its security certificate."
    if "ERR_TOO_MANY_REDIRECTS" in error:
        return "The website keeps redirecting and never arrives at a page."
    if "ERR_TIMED_OUT" in error or "ERR_CONNECTION_TIMED_OUT" in error:
        return TOOK_TOO_LONG
    return "The website did not answer with a page."


def explain_status(status: int) -> str:
    if status in (401, 403):
        return f"The website refused to show this page (error {status})."
    if status in (404, 410):
        return f"The website says that this page does not exist (error {status})."
    if status == 429:
        return "The website received too many requests. Please try again later (error 429)."
    return f"The website answered with an error page instead of the page (error {status})."


def take_snapshot(page: Page, visit: Visit) -> Snapshot:
    try:
        return collect_facts(page)
    except PlaywrightError as error:
        if not any(message in str(error) for message in PAGE_HAS_MOVED_ON):
            raise
    # The page has just moved on to another address. Wait for that one and try again.
    page.wait_for_load_state("load")
    visit.check()
    return collect_facts(page)


def collect_facts(page: Page) -> Snapshot:
    if page.evaluate("document.contentType") not in PAGE_TYPES:
        raise ScanFailed(NOT_A_PAGE)
    page.evaluate(SCROLL_THROUGH)
    facts = run_in_own_world(page, SNAPSHOT_SCRIPT)
    if len(facts) > MAX_FACTS_LENGTH:
        raise ScanFailed(TOO_MANY_ELEMENTS)
    return Snapshot.model_validate_json(facts)


def run_in_own_world(page: Page, script: str) -> str:
    """Run a script that sees the page, but not the changes that the page made to JavaScript.

    Some pages replace built-in functions such as JSON.stringify. With page.evaluate our script
    would use those, and could fail or even be given a false result. Browser extensions work in
    a separate "world" for the same reason.
    """
    session = page.context.new_cdp_session(page)
    try:
        frame_id = session.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
        world = session.send("Page.createIsolatedWorld", {"frameId": frame_id})
        answer = session.send(
            "Runtime.evaluate",
            {
                "expression": f"({script.strip().removesuffix(';')})()",
                "contextId": world["executionContextId"],
                "returnByValue": True,
            },
        )
    finally:
        with suppress(PlaywrightError):  # the page may be gone already
            session.detach()
    if "exceptionDetails" in answer:
        problem = answer["exceptionDetails"].get("exception", {}).get("description", "")
        if "TOO_MANY_ELEMENTS" in problem:
            raise ScanFailed(TOO_MANY_ELEMENTS)
        raise PlaywrightError(problem)
    return answer["result"]["value"]


def take_screenshot(page: Page) -> Screenshot | None:
    """A picture of the page from the top, or None: a scan is useful without it too."""
    try:
        page_height = page.evaluate("document.documentElement.scrollHeight")
        height = min(max(page_height, VIEWPORT_HEIGHT), MAX_SCREENSHOT_HEIGHT)
        page.evaluate(HIDE_BELOW_PICTURE, height)
        for quality in (80, 60, 40, 20):
            data = page.screenshot(
                type="jpeg",
                quality=quality,
                full_page=True,
                clip={"x": 0, "y": 0, "width": WIDTH, "height": height},
                animations="disabled",
                timeout=10_000,
            )
            if len(data) <= MAX_SCREENSHOT_BYTES:
                break
        return Screenshot(data, WIDTH, height)
    except PlaywrightTimeout:
        log.warning("No screenshot: it took too long")
        return None
