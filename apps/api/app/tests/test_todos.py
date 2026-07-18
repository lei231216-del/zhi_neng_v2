from fastapi.testclient import TestClient

from app.main import app
from app.services.todo_service import build_create_todo_result


def test_build_create_todo_result_contains_title_and_assignee():
    result = build_create_todo_result(
        title="Confirm sick leave",
        description="Manager reviews request",
        assignee_name="Bob Li",
    )

    assert result["title"] == "Confirm sick leave"
    assert result["assignee_name"] == "Bob Li"
    assert result["status"] == "pending"


def test_create_todo_route_returns_pending_todo():
    client = TestClient(app)
    response = client.post(
        "/todos",
        json={
            "title": "Confirm sick leave",
            "description": "Manager reviews request",
            "assignee_name": "Bob Li",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "pending"
