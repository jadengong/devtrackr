"""Tests for the activity API."""

from fastapi.testclient import TestClient

from src.core.dependencies import get_db
from src.core.security import create_access_token
from src.main import app
from src.models import User


def test_activity_is_scoped_to_authenticated_user(db_session, test_user, monkeypatch):
    other_user = User(
        email="other@example.com",
        username="other-user",
        hashed_password=test_user.hashed_password,
        is_active=True,
    )
    db_session.add(other_user)
    db_session.commit()

    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db_session)

    owner_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': test_user.email})}"
    }
    other_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': other_user.email})}"
    }

    with TestClient(app) as client:
        task = client.post(
            "/tasks", json={"title": "Private task"}, headers=owner_headers
        )
        assert task.status_code == 201, task.text

        owner_activity = client.get("/activity", headers=owner_headers)
        assert owner_activity.status_code == 200, owner_activity.text
        assert [event["entity_id"] for event in owner_activity.json()["items"]] == [
            task.json()["id"]
        ]

        other_activity = client.get("/activity", headers=other_headers)
        assert other_activity.status_code == 200, other_activity.text
        assert other_activity.json()["items"] == []
