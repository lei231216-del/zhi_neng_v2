from fastapi.testclient import TestClient

from app.main import app
from app.services.approval_service import build_leave_approval_result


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
