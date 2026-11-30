"""Smoke test for the API against a freshly migrated PostgreSQL database."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from src.core.database import engine
from src.main import app
from src.models import ActivityLog, TimeEntry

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


@pytest.mark.parametrize("operation", ["update", "unarchive"])
def test_task_change_rolls_back_when_activity_insert_fails(operation):
    assert engine.dialect.name == "postgresql"

    def invalidate_activity_description(mapper, connection, activity):
        activity.description = None

    with TestClient(app, raise_server_exceptions=False) as client:
        credentials = {
            "email": f"{operation}-rollback-smoke@example.com",
            "password": "rollback-smoke-password",
        }
        registration = client.post(
            "/auth/register",
            json={**credentials, "username": f"{operation}-rollback-smoke"},
        )
        assert registration.status_code == 201, registration.text

        login = client.post("/auth/login", json=credentials)
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        created_task = client.post(
            "/tasks", json={"title": "Original task title"}, headers=headers
        )
        assert created_task.status_code == 201, created_task.text
        task_id = created_task.json()["id"]
        task_url = f"/tasks/{task_id}"
        archived = operation == "unarchive"
        if archived:
            response = client.delete(task_url, headers=headers)
            assert response.status_code == 204, response.text

        activity_before = client.get("/activity", headers=headers)
        assert activity_before.status_code == 200, activity_before.text

        method = "POST" if archived else "PATCH"
        change_url = f"{task_url}/unarchive" if archived else task_url
        payload = (
            None
            if archived
            else {"title": "Updated task title", "due_date": "2030-01-01T12:00:00Z"}
        )
        event.listen(ActivityLog, "before_insert", invalidate_activity_description)
        try:
            response = client.request(method, change_url, json=payload, headers=headers)
        finally:
            event.remove(ActivityLog, "before_insert", invalidate_activity_description)
        assert response.status_code == 500, response.text

        activity_after = client.get("/activity", headers=headers)
        assert activity_after.status_code == 200, activity_after.text
        assert activity_after.json()["items"] == activity_before.json()["items"]

        task_after = client.get(task_url, headers=headers)
        assert task_after.status_code == 200, task_after.text
        assert task_after.json()["title"] == "Original task title"
        assert task_after.json()["is_archived"] is archived
        assert task_after.json()["due_date"] is None

        retry = client.request(method, change_url, json=payload, headers=headers)
        assert retry.status_code == 200, retry.text
        assert retry.json()["is_archived"] is False
        if not archived:
            assert retry.json()["title"] == payload["title"]
            assert retry.json()["due_date"] == payload["due_date"]

        activity = client.get("/activity", headers=headers)
        assert activity.status_code == 200, activity.text
        entries = activity.json()["items"]
        assert len(entries) == len(activity_before.json()["items"]) + 1
        assert entries[0]["entity_id"] == task_id
        assert entries[0]["activity_type"] == (
            "task_unarchived" if archived else "task_updated"
        )


def test_concurrent_timer_starts_allow_one_active_timer():
    assert engine.dialect.name == "postgresql"

    before_insert = Barrier(2, timeout=10)

    def synchronize_inserts(mapper, connection, time_entry):
        before_insert.wait()

    with TestClient(app) as client:
        credentials = {
            "email": "timer-race-smoke@example.com",
            "password": "timer-race-smoke-password",
        }
        registration = client.post(
            "/auth/register", json={**credentials, "username": "timer-race-smoke"}
        )
        assert registration.status_code == 201, registration.text

        login = client.post("/auth/login", json=credentials)
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        first_task = client.post(
            "/tasks", json={"title": "First timer"}, headers=headers
        )
        assert first_task.status_code == 201, first_task.text
        second_task = client.post(
            "/tasks", json={"title": "Second timer"}, headers=headers
        )
        assert second_task.status_code == 201, second_task.text

        event.listen(TimeEntry, "before_insert", synchronize_inserts)
        try:
            with ThreadPoolExecutor(max_workers=2) as executor:
                modern = executor.submit(
                    client.post,
                    "/time/start",
                    json={"task_id": first_task.json()["id"]},
                    headers=headers,
                )
                legacy = executor.submit(
                    client.post,
                    f"/tasks/{second_task.json()['id']}/start-timer",
                    headers=headers,
                )
                modern_response = modern.result()
                legacy_response = legacy.result()
        finally:
            event.remove(TimeEntry, "before_insert", synchronize_inserts)

        statuses = (modern_response.status_code, legacy_response.status_code)
        assert statuses in {(201, 400), (400, 200)}, (
            modern_response.text,
            legacy_response.text,
        )
        winner = (
            modern_response if modern_response.status_code == 201 else legacy_response
        )
        loser = legacy_response if winner is modern_response else modern_response
        assert "already have an active timer" in loser.text

        active = client.get("/time/active", headers=headers)
        assert active.status_code == 200, active.text
        assert active.json()["time_entry_id"] == winner.json()["id"]
