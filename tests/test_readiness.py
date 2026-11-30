"""Tests for service readiness and liveness probes."""

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from src.core.database import engine
from src.main import app


def test_readiness_reports_ready_when_database_responds():
    with TestClient(app) as client:
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_database_failure_affects_readiness_but_not_liveness(monkeypatch):
    def unavailable():
        raise OperationalError(None, None, OSError("database is unavailable"))

    monkeypatch.setattr(engine, "connect", unavailable)

    with TestClient(app) as client:
        response = client.get("/ready")
        liveness = client.get("/live")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert "database is unavailable" not in response.text
    assert liveness.status_code == 200
    assert liveness.json() == {"status": "ok"}
