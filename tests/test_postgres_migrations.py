"""Smoke test for the API against a freshly migrated PostgreSQL database."""

import os

import pytest
from fastapi.testclient import TestClient

from src.core.database import engine
from src.main import app


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_SMOKE_TEST") != "1",
    reason="requires a disposable PostgreSQL database migrated to head",
)
def test_task_creation_records_activity_after_migrations():
    assert engine.dialect.name == "postgresql"

    with TestClient(app) as client:
        credentials = {
            "email": "migration-smoke@example.com",
            "password": "migration-smoke-password",
        }
        registration = client.post(
            "/auth/register", json={**credentials, "username": "migration-smoke"}
        )
        assert registration.status_code == 201, registration.text

        login = client.post("/auth/login", json=credentials)
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        task = client.post(
            "/tasks", json={"title": "Migration smoke test"}, headers=headers
        )
        assert task.status_code == 201, task.text

        activity = client.get("/activity", headers=headers)
        assert activity.status_code == 200, activity.text
        assert any(
            event["activity_type"] == "task_created"
            and event["entity_type"] == "task"
            and event["entity_id"] == task.json()["id"]
            for event in activity.json()["items"]
        ), activity.text
