"""Shared preparations for the tests. pytest finds the functions here by their name."""

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.config import Settings
from app.main import create_app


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
