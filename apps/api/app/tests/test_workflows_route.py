from fastapi.testclient import TestClient

from app.core.database import reset_database
from app.main import app


def setup_function() -> None:
    reset_database()


def test_workflows_analyze_route_returns_procurement_analysis():
    client = TestClient(app)

    response = client.post(
        "/workflows/analyze",
        json={
            "session_id": "proc-route-1",
            "user_id": 1,
            "message": "我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["workflow_type"] == "procurement_request"
    assert body["draft"]["item_name"] == "MacBook Pro"
    assert body["proposed_actions"][0]["action_type"] == "create_procurement_request"
    assert body["approval_chain"][-1]["role"] == "general_manager"


def test_workflows_analyze_route_rejects_policy_question_without_action():
    client = TestClient(app)

    response = client.post(
        "/workflows/analyze",
        json={
            "session_id": "policy-route-1",
            "user_id": 1,
            "message": "预算制度是什么？",
        },
    )

    assert response.status_code == 400


def test_workflows_analyze_route_rejects_unsupported_workflow_type():
    client = TestClient(app)

    response = client.post(
        "/workflows/analyze",
        json={
            "session_id": "unsupported-workflow-1",
            "user_id": 1,
            "workflow_type": "reimbursement_request",
            "message": "我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        },
    )

    assert response.status_code == 400
