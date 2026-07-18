from fastapi.testclient import TestClient

from app.main import app
from app.services.agent_service import AgentService


def test_agent_registers_proposed_actions_with_ids():
    result = AgentService().handle_message(
        session_id="life-1",
        user_id=1,
        message="我明天下午病假，帮我发起审批并提醒主管",
    )

    action = result["proposed_actions"][0]

    assert action["action_id"]
    assert action["status"] == "proposed"


def test_repeated_messages_in_same_session_get_fresh_action_ids():
    service = AgentService()
    first_result = service.handle_message(
        session_id="life-repeat",
        user_id=1,
        message="我明天下午病假，帮我发起审批并提醒主管",
    )
    second_result = service.handle_message(
        session_id="life-repeat",
        user_id=1,
        message="我明天下午病假，帮我发起审批并提醒主管",
    )

    assert first_result["proposed_actions"][0]["action_id"] != (
        second_result["proposed_actions"][0]["action_id"]
    )


def test_confirm_action_executes_business_operation():
    client = TestClient(app)
    message_response = client.post(
        "/agent/message",
        json={
            "session_id": "life-2",
            "user_id": 1,
            "message": "我明天下午病假，帮我发起审批并提醒主管",
        },
    )
    action_id = message_response.json()["proposed_actions"][0]["action_id"]

    response = client.post(f"/agent/actions/{action_id}/confirm")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "executed"
    assert body["execution_result"]["approval_type"] == "leave"
    assert body["audit_event"]["event_type"] == "action_executed"


def test_reject_action_records_rejection_without_execution():
    client = TestClient(app)
    message_response = client.post(
        "/agent/message",
        json={
            "session_id": "life-3",
            "user_id": 1,
            "message": "我明天下午病假，帮我发起审批并提醒主管",
        },
    )
    action_id = message_response.json()["proposed_actions"][1]["action_id"]

    response = client.post(f"/agent/actions/{action_id}/reject")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "rejected"
    assert body["execution_result"] is None
    assert body["audit_event"]["event_type"] == "action_rejected"
