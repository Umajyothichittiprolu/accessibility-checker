from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_is_ok_when_the_database_answers(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_says_so_when_the_database_is_away():
    # Nothing listens on port 1.
    settings = Settings(
        _env_file=None,
        mongodb_url="mongodb://127.0.0.1:1",
        database_name="access_check_test",
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"detail": "The database cannot be reached right now."}
