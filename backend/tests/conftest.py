"""Shared preparations for the tests. pytest finds the functions here by their name."""

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from pymongo import MongoClient

from app.config import Settings
from app.main import create_app
from app.scanner import run_in_own_world
from app.snapshot import SNAPSHOT_SCRIPT, Snapshot

PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Test page</title>{head}</head>
<body style="margin: 8px; font: 16px Arial; color: #111; background: #fff">{body}</body>
</html>"""


@pytest.fixture
def settings() -> Settings:
    # _env_file=None: the tests must not depend on the .env file of this computer.
    return Settings(
        _env_file=None,
        database_name="access_check_test",
        allow_local_sites=True,
        scans_per_minute=1000,
    )


@pytest.fixture
def database(settings):
    """The test database, emptied before every test."""
    # This is the only place that erases data, so make sure it is never the real database.
    assert settings.database_name.endswith("_test")
    with MongoClient(settings.mongodb_url, serverSelectionTimeoutMS=3000, tz_aware=True) as client:
        client.drop_database(settings.database_name)
        yield client[settings.database_name]
        client.drop_database(settings.database_name)


@pytest.fixture
def client(settings, database):
    """The whole application, without a network in between."""
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def snapshot():
    """A function that shows HTML in the real Edge browser and returns the facts about it."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1280, "height": 800})

        def take(body: str = "", head: str = "", html: str | None = None) -> Snapshot:
            page.set_content(html or PAGE.format(body=body, head=head))
            return Snapshot.model_validate_json(run_in_own_world(page, SNAPSHOT_SCRIPT))

        yield take
        browser.close()
