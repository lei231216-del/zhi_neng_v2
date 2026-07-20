from fastapi.testclient import TestClient

from app.core.database import reset_database
from app.main import app


def setup_function() -> None:
    reset_database()


def test_procurement_analysis_is_persisted_and_replayable() -> None:
    client = TestClient(app)

    analyze_response = client.post(
        "/workflows/analyze",
        json={
            "session_id": "workflow-replay-1",
            "user_id": 1,
            "message": "我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        },
    )

    assert analyze_response.status_code == 200
    analyzed = analyze_response.json()
    workflow_id = analyzed["workflow_id"]

    detail_response = client.get(f"/workflows/{workflow_id}")

    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["workflow_id"] == workflow_id
    assert detail["status"] == "awaiting_confirmation"
    assert detail["workflow_type"] == "procurement_request"
    assert detail["draft"]["item_name"] == "MacBook Pro"
    assert detail["approval_chain"][-1]["role"] == "general_manager"
    assert detail["proposed_action_ids"] == [analyzed["proposed_actions"][0]["action_id"]]
    assert (
        detail["proposed_actions"][0]["action_id"] == (analyzed["proposed_actions"][0]["action_id"])
    )
    assert detail["proposed_actions"][0]["status"] == "proposed"
    assert detail["trace"][-1]["step"] == "persist_workflow"


def test_workflow_list_returns_recent_persisted_instances() -> None:
    client = TestClient(app)
    client.post(
        "/workflows/analyze",
        json={
            "session_id": "workflow-list-1",
            "user_id": 1,
            "message": "我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        },
    )

    response = client.get("/workflows")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["session_id"] == "workflow-list-1"
    assert body[0]["status"] == "awaiting_confirmation"
    assert body[0]["summary"] == "采购申请：MacBook Pro / 60000 元"


def test_rejecting_linked_action_updates_workflow_status() -> None:
    client = TestClient(app)
    analyze_response = client.post(
        "/workflows/analyze",
        json={
            "session_id": "workflow-reject-1",
            "user_id": 1,
            "message": "我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        },
    )
    analyzed = analyze_response.json()
    action_id = analyzed["proposed_actions"][0]["action_id"]

    reject_response = client.post(f"/agent/actions/{action_id}/reject", json={"user_id": 1})
    detail_response = client.get(f"/workflows/{analyzed['workflow_id']}")

    assert reject_response.status_code == 200
    assert detail_response.status_code == 200
    assert detail_response.json()["status"] == "rejected"


def test_executing_linked_action_updates_workflow_status() -> None:
    client = TestClient(app)
    analyze_response = client.post(
        "/workflows/analyze",
        json={
            "session_id": "workflow-executed-1",
            "user_id": 1,
            "message": "我想采购 3 台 MacBook Pro，预算 6 万，供应商 Apple Store，报价单 Q-2026-001，给算法组新同事使用。",
        },
    )
    analyzed = analyze_response.json()
    action_id = analyzed["proposed_actions"][0]["action_id"]

    confirm_response = client.post(
        f"/agent/actions/{action_id}/confirm",
        json={"user_id": 1},
    )
    detail_response = client.get(f"/workflows/{analyzed['workflow_id']}")

    assert confirm_response.status_code == 200
    assert detail_response.status_code == 200
    assert detail_response.json()["status"] == "executed"


def test_blocked_procurement_confirmation_updates_workflow_status() -> None:
    client = TestClient(app)
    analyze_response = client.post(
        "/workflows/analyze",
        json={
            "session_id": "workflow-blocked-1",
            "user_id": 1,
            "message": "我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        },
    )
    analyzed = analyze_response.json()
    action_id = analyzed["proposed_actions"][0]["action_id"]

    confirm_response = client.post(
        f"/agent/actions/{action_id}/confirm",
        json={"user_id": 1},
    )
    detail_response = client.get(f"/workflows/{analyzed['workflow_id']}")

    assert confirm_response.status_code == 200
    assert confirm_response.json()["status"] == "blocked"
    assert confirm_response.json()["execution_result"]["status"] == "blocked"
    assert "vendor and quote" in confirm_response.json()["execution_result"]["reason"]
    assert confirm_response.json()["audit_event"]["event_type"] == "action_blocked"
    assert detail_response.status_code == 200
    assert detail_response.json()["status"] == "blocked"
    assert detail_response.json()["proposed_actions"][0]["status"] == "blocked"
    assert detail_response.json()["proposed_actions"][0]["execution_result"]["status"] == "blocked"
    assert (
        "vendor and quote"
        in detail_response.json()["proposed_actions"][0]["execution_result"]["reason"]
    )
