"""The scan endpoints with a real MongoDB. Most tests replace the browser by a quick stand-in."""

import threading
import time
from datetime import UTC, datetime, timedelta

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app import worker
from app.main import create_app
from app.scanner import ScanFailed, ScannedPage, Screenshot
from app.snapshot import Snapshot
from tests.servers import local_server
from tests.test_scanner import BAD_PAGE, GOOD_PAGE


def wait_until_finished(client, scan_id):
    for _ in range(400):
        scan = client.get(f"/api/scans/{scan_id}").json()
        if scan["status"] in ("done", "failed"):
            return scan
        time.sleep(0.05)
    raise AssertionError("The scan did not finish")


def start(client, url):
    response = client.post("/api/scans", json={"url": url})
    assert response.status_code == 202, response.text
    return response.json()["id"]


def page_without_problems(url, title="A page"):
    empty = Snapshot(title=title, lang="en", root_html="<html>", viewports=[], elements=[])
    return ScannedPage(url, empty, Screenshot(b"jpeg", 1280, 800))


@pytest.fixture
def quick_scan(monkeypatch):
    def scan_page(url, settings, stop):
        if "broken" in url:
            raise RuntimeError("Something nobody expected")
        if "missing" in url:
            raise ScanFailed("This address was not found.")
        return page_without_problems(url)

    monkeypatch.setattr(worker, "scan_page", scan_page)


@pytest.fixture
def paused_scan(monkeypatch):
    """Scans that wait until the test sets this event."""
    go_on = threading.Event()

    def scan_page(url, settings, stop):
        while not go_on.wait(0.05):
            if stop.was_used:
                raise ScanFailed("Stopped")
        return page_without_problems(url)

    monkeypatch.setattr(worker, "scan_page", scan_page)
    yield go_on
    go_on.set()


def wait_for_status(client, scan_id, status):
    for _ in range(100):
        if client.get(f"/api/scans/{scan_id}").json()["status"] == status:
            return
        time.sleep(0.02)
    raise AssertionError(f"The scan never became {status}")


# ---------- The whole way, with the real browser ----------


def test_whole_life_of_a_scan(client):
    with local_server({"/": BAD_PAGE}) as site:
        response = client.post("/api/scans", json={"url": f" {site.url} "})
        assert response.status_code == 202
        started = response.json()
        assert started["status"] == "queued"
        assert started["url"] == site.url
        assert started["host"] == "127.0.0.1"
        assert started["createdAt"].endswith("Z")
        assert started["finalUrl"] is started["score"] is started["finishedAt"] is None
        assert "issues" not in started

        scan = wait_until_finished(client, started["id"])

    assert scan["status"] == "done", scan["error"]
    assert scan["finalUrl"] == f"{site.url}/"
    assert 0 <= scan["score"] < 50
    assert len(scan["issues"]) == 13
    assert scan["passedRules"] == []
    assert scan["counts"]["critical"] == 3
    contrast = next(issue for issue in scan["issues"] if issue["ruleId"] == "color-contrast")
    assert contrast["elements"][0]["contrast"]["foreground"] == "#aaaaaa"
    assert contrast["elements"][0]["box"]["width"] > 0
    assert contrast["wcag"][0]["level"] == "AA"

    picture = client.get(scan["screenshot"]["url"])
    assert picture.headers["content-type"] == "image/jpeg"
    assert picture.content.startswith(b"\xff\xd8\xff")

    assert client.delete(f"/api/scans/{scan['id']}").status_code == 204
    assert client.get(f"/api/scans/{scan['id']}").status_code == 404
    assert client.get(scan["screenshot"]["url"]).status_code == 404


def test_page_gets_better(client):
    pages = {"/": BAD_PAGE}
    with local_server(pages) as site:
        before = wait_until_finished(client, start(client, site.url))
        pages["/"] = GOOD_PAGE
        after = wait_until_finished(client, start(client, site.url))
    assert after["score"] == 100
    assert after["pageTitle"] == "Good page"
    assert after["issues"] == []
    assert len(after["passedRules"]) == 13
    previous = after["previous"]
    assert before["previous"] is None
    assert previous["id"] == before["id"]
    assert previous["score"] == before["score"]
    assert previous["newCount"] == 0
    assert previous["fixedCount"] == sum(before["counts"].values())

    trend = client.get(f"/api/scans/{before['id']}/trend").json()
    assert [(point["id"], point["score"]) for point in trend] == [
        (before["id"], before["score"]),
        (after["id"], 100),
    ]


# ---------- Starting ----------


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"url": ""}, "Please enter a web address."),
        ({}, "Please enter a web address."),
        ({"url": None}, "Please enter a web address."),
        ({"url": 5}, "Please enter a web address."),
        ([], "Please send a web address as JSON"),
        ({"url": "ftp://example.com"}, "http:// or https://"),
        ({"url": "https://a:b@example.com"}, "user name"),
        ({"url": "x" * 3000}, "too long"),
    ],
)
def test_bad_addresses(client, body, message):
    response = client.post("/api/scans", json=body)
    assert response.status_code == 422
    assert message in response.json()["detail"]


def test_body_that_is_not_json(client):
    response = client.post(
        "/api/scans", content="{oops", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert "Please send a web address as JSON" in response.json()["detail"]


@pytest.mark.parametrize(
    "url",
    ["http://127.0.0.1", "192.168.1.1", "http://[::1]/", "http://2130706433.", "http://127.1"],
)
def test_private_addresses_are_refused_at_once(settings, database, url):
    strict = settings.model_copy(update={"allow_local_sites": False})
    with TestClient(create_app(strict)) as client:
        response = client.post("/api/scans", json={"url": url})
        assert response.status_code == 422
        assert "private network" in response.json()["detail"]
        assert client.get("/api/scans").json()["total"] == 0


def test_throttle(settings, database, quick_scan):
    limited = settings.model_copy(update={"scans_per_minute": 2})
    with TestClient(create_app(limited)) as client:
        codes = [client.post("/api/scans", json={"url": "a.example"}).status_code for _ in "123"]
    assert codes == [202, 202, 429]


def test_full_queue(client, paused_scan):
    running = start(client, "first.example")
    wait_for_status(client, running, "running")
    for number in range(10):
        start(client, f"{number}.example")
    response = client.post("/api/scans", json={"url": "one-too-many.example"})
    assert response.status_code == 429
    assert "waiting" in response.json()["detail"]


def test_scans_run_one_at_a_time_in_order(client, paused_scan):
    first, second = start(client, "first.example"), start(client, "second.example")
    wait_for_status(client, first, "running")
    assert client.get(f"/api/scans/{second}").json()["status"] == "queued"
    paused_scan.set()
    ends = [wait_until_finished(client, scan_id)["finishedAt"] for scan_id in (first, second)]
    assert ends == sorted(ends)


def test_failures_are_explained_and_do_not_stop_the_worker(client, quick_scan):
    missing = wait_until_finished(client, start(client, "missing.example"))
    broken = wait_until_finished(client, start(client, "broken.example"))
    fine = wait_until_finished(client, start(client, "fine.example"))
    assert (missing["status"], missing["error"]) == ("failed", "This address was not found.")
    assert (broken["status"], broken["error"]) == (
        "failed",
        "Something went wrong while checking this page.",
    )
    assert missing["screenshot"] is missing["score"] is missing["finalUrl"] is None
    assert fine["status"] == "done"


# ---------- Reading ----------


def add_scans(database, *scans):
    """Put finished scans into the database, each one a minute newer than the one before."""
    first = datetime(2026, 1, 1, tzinfo=UTC)
    documents = [
        {
            "url": "https://example.com",
            "finalUrl": "https://example.com/",
            "pageTitle": "Example",
            "host": "example.com",
            "status": "done",
            "error": None,
            "createdAt": first + timedelta(minutes=number),
            "finishedAt": first + timedelta(minutes=number),
            "score": 100,
            "counts": {"critical": 0, "serious": 0, "moderate": 0},
            "issues": [],
            "needsReview": [],
            "passedRules": [],
            "screenshot": None,
        }
        | scan
        for number, scan in enumerate(scans)
    ]
    database["scans"].insert_many(documents)
    return [str(document["_id"]) for document in documents]


def test_list_is_newest_first_and_in_pages(client, database):
    ids = add_scans(database, *({} for _ in range(25)))
    first = client.get("/api/scans").json()
    assert (first["total"], first["page"], first["pageSize"]) == (25, 1, 10)
    assert [item["id"] for item in first["items"]] == ids[:14:-1]
    assert "issues" not in first["items"][0]

    last = client.get("/api/scans?page=3&pageSize=10").json()
    assert [item["id"] for item in last["items"]] == ids[4::-1]
    assert client.get("/api/scans?page=99").json()["items"] == []


@pytest.mark.parametrize("query", ["page=0", "page=x", "pageSize=0", "pageSize=1000", "page=1e99"])
def test_bad_paging(client, query):
    response = client.get(f"/api/scans?{query}")
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


@pytest.mark.parametrize(
    ("search", "found"),
    [
        ("shop", ["Shop (50% off)", "Other"]),
        ("SHOP.example", ["Shop (50% off)", "Other"]),
        ("shopXexample", []),  # the dot is a dot, not "any character"
        ("(50% off)", ["Shop (50% off)"]),
        ("a+b*c", ["a+b*c [1]"]),
        ("[1]", ["a+b*c [1]"]),
        ("(", ["Shop (50% off)"]),
        ("\\", []),
        ("^", []),
        ("shop\x00", ["Shop (50% off)", "Other"]),
        ("zürich", ["Café Zürich"]),
        ("  ", ["Café Zürich", "a+b*c [1]", "Shop (50% off)", "Other"]),
    ],
)
def test_search_is_plain_text(client, database, search, found):
    add_scans(
        database,
        {"pageTitle": "Other", "url": "shop.example", "finalUrl": "https://shop.example/x"},
        {"pageTitle": "Shop (50% off)", "finalUrl": "https://shop.example/"},
        {"pageTitle": "a+b*c [1]"},
        {"pageTitle": "Café Zürich"},
    )
    response = client.get("/api/scans", params={"search": search})
    assert response.status_code == 200
    assert [item["pageTitle"] for item in response.json()["items"]] == found


@pytest.mark.parametrize("scan_id", ["1", "x" * 24, str(ObjectId()), "%00", "äöü"])
@pytest.mark.parametrize("part", ["", "/screenshot", "/trend"])
def test_unknown_or_malformed_ids(client, scan_id, part):
    response = client.get(f"/api/scans/{scan_id}{part}")
    assert response.status_code == 404
    assert "does not exist" in response.json()["detail"]
    assert client.delete(f"/api/scans/{scan_id}").status_code == 404


def test_previous_scan_is_of_the_same_page_and_finished(client, database):
    ids = add_scans(
        database,
        {"score": 10},
        {"score": 20},
        {"status": "failed", "score": None},
        {"finalUrl": "https://example.com/other", "score": 30},
        {"score": 40},
        {"score": 50},
    )
    assert client.get(f"/api/scans/{ids[4]}").json()["previous"]["id"] == ids[1]
    assert client.get(f"/api/scans/{ids[0]}").json()["previous"] is None
    assert client.get(f"/api/scans/{ids[2]}").json()["previous"] is None

    client.delete(f"/api/scans/{ids[1]}")
    assert client.get(f"/api/scans/{ids[4]}").json()["previous"]["id"] == ids[0]


def test_trend_shows_the_newest_twenty_with_the_oldest_first(client, database):
    ids = add_scans(database, *({"score": number} for number in range(23)), {"status": "failed"})
    trend = client.get(f"/api/scans/{ids[0]}/trend").json()
    assert [point["score"] for point in trend] == list(range(3, 23))


# ---------- Deleting ----------


def test_running_scan_cannot_be_deleted_but_a_waiting_one_can(client, paused_scan):
    running, waiting = start(client, "a.example"), start(client, "b.example")
    wait_for_status(client, running, "running")
    response = client.delete(f"/api/scans/{running}")
    assert response.status_code == 409
    assert "still running" in response.json()["detail"]
    assert client.delete(f"/api/scans/{waiting}").status_code == 204

    paused_scan.set()
    wait_until_finished(client, running)
    assert client.delete(f"/api/scans/{running}").status_code == 204
    assert client.get("/api/scans").json()["total"] == 0


def test_delete_removes_the_screenshot(client, database, quick_scan):
    scan_id = start(client, "a.example")
    wait_until_finished(client, scan_id)
    assert database["screenshots"].count_documents({}) == 1
    client.delete(f"/api/scans/{scan_id}")
    assert database["screenshots"].count_documents({}) == 0


# ---------- Stopping and starting the app ----------


def test_restart_cleans_up_what_was_left_behind(settings, database, quick_scan):
    running, queued, done = add_scans(
        database, {"status": "running"}, {"status": "queued"}, {"status": "done"}
    )
    with TestClient(create_app(settings)) as client:
        for scan_id in (running, queued):
            scan = wait_until_finished(client, scan_id)
            assert scan["status"] == "failed"
            assert "interrupted" in scan["error"]
        assert client.get(f"/api/scans/{done}").json()["status"] == "done"
        # And new scans work.
        assert wait_until_finished(client, start(client, "a.example"))["status"] == "done"


def test_stopping_the_app_does_not_wait_for_the_scan(settings, database, paused_scan):
    with TestClient(create_app(settings)) as client:
        scan_id = start(client, "a.example")
        wait_for_status(client, scan_id, "running")
        stopped_at = time.monotonic()
    assert time.monotonic() - stopped_at < 3
    scan = database["scans"].find_one({"_id": ObjectId(scan_id)})
    assert scan["status"] == "failed"
    assert "interrupted" in scan["error"]
