"""Smoke test for the API against a freshly migrated PostgreSQL database."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from src.core.database import engine
from src.main import app
from src.models import ActivityLog

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_POSTGRES_SMOKE_TEST") != "1",
        reason="requires a disposable PostgreSQL database migrated to head",
    ),
]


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


def test_task_search_after_migrations():
    assert engine.dialect.name == "postgresql"

    with TestClient(app) as client:
        credentials = {
            "email": "search-smoke@example.com",
            "password": "search-smoke-password",
        }
        registration = client.post(
            "/auth/register", json={**credentials, "username": "search-smoke"}
        )
        assert registration.status_code == 201, registration.text

        login = client.post("/auth/login", json=credentials)
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        matching_task = client.post(
            "/tasks", json={"title": "Prepare quarterly budget"}, headers=headers
        )
        assert matching_task.status_code == 201, matching_task.text
        unrelated_task = client.post(
            "/tasks", json={"title": "Schedule team lunch"}, headers=headers
        )
        assert unrelated_task.status_code == 201, unrelated_task.text

        matching_search = client.get(
            "/tasks/search", params={"q": "budget"}, headers=headers
        )
        assert matching_search.status_code == 200, matching_search.text
        assert [task["id"] for task in matching_search.json()["items"]] == [
            matching_task.json()["id"]
        ]

        absent_search = client.get(
            "/tasks/search", params={"q": "volcano"}, headers=headers
        )
        assert absent_search.status_code == 200, absent_search.text
        assert absent_search.json()["items"] == []


def test_task_creation_rolls_back_when_activity_insert_fails():
    assert engine.dialect.name == "postgresql"

    def invalidate_activity_description(mapper, connection, activity):
        activity.description = None

    with TestClient(app, raise_server_exceptions=False) as client:
        credentials = {
            "email": "rollback-smoke@example.com",
            "password": "rollback-smoke-password",
        }
        registration = client.post(
            "/auth/register", json={**credentials, "username": "rollback-smoke"}
        )
        assert registration.status_code == 201, registration.text

        login = client.post("/auth/login", json=credentials)
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        event.listen(ActivityLog, "before_insert", invalidate_activity_description)
        try:
            task = client.post(
                "/tasks", json={"title": "Rollback smoke test"}, headers=headers
            )
        finally:
            event.remove(ActivityLog, "before_insert", invalidate_activity_description)
        assert task.status_code == 500, task.text

        activity = client.get("/activity", headers=headers)
        assert activity.status_code == 200, activity.text
        assert activity.json()["items"] == []

        tasks = client.get("/tasks", headers=headers)
        assert tasks.status_code == 200, tasks.text
        assert tasks.json()["items"] == []
