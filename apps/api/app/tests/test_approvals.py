from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.database import engine, reset_database
from app.domain.approvals import Approval
from app.main import app
from app.services.approval_service import build_leave_approval_result


def setup_function() -> None:
    reset_database()


def test_build_leave_approval_result_contains_reason():
    result = build_leave_approval_result(
        requester_name="Alice Zhang",
        reason="Fever",
        start_at="2026-07-19T14:00:00+08:00",
        end_at="2026-07-19T18:00:00+08:00",
    )

    assert result["approval_type"] == "leave"
    assert result["reason"] == "Fever"
    assert result["status"] == "waiting"
    assert result["approver_id"] is not None

    with Session(engine) as session:
        approval = session.exec(select(Approval)).one()

    assert approval.id == result["id"]
    assert approval.reason == "Fever"


def test_create_leave_approval_route_returns_waiting_approval():
    client = TestClient(app)
    response = client.post(
        "/approvals/leave",
        json={
            "requester_name": "Alice Zhang",
            "reason": "Fever",
            "start_at": "2026-07-19T14:00:00+08:00",
            "end_at": "2026-07-19T18:00:00+08:00",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "waiting"

    with Session(engine) as session:
        assert session.exec(select(Approval)).one().status == "waiting"
