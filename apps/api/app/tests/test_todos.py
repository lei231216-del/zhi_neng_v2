from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.database import engine, reset_database
from app.domain.todos import Todo
from app.main import app
from app.services.todo_service import build_create_todo_result


def setup_function() -> None:
    reset_database()


def test_build_create_todo_result_contains_title_and_assignee():
    result = build_create_todo_result(
        title="Confirm sick leave",
        description="Manager reviews request",
        assignee_name="Bob Li",
    )

    assert result["title"] == "Confirm sick leave"
    assert result["assignee_name"] == "Bob Li"
    assert result["status"] == "pending"
    assert result["assignee_id"] == 2

    with Session(engine) as session:
        todo = session.exec(select(Todo)).one()

    assert todo.id == result["id"]
    assert todo.assignee_id == 2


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

    with Session(engine) as session:
        assert session.exec(select(Todo)).one().title == "Confirm sick leave"
