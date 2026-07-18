from fastapi.testclient import TestClient

from app.main import app
from app.services.agent_service import AgentService


def test_agent_proposes_leave_approval_and_todo_for_sick_leave_request():
    result = AgentService().handle_message(
        session_id="s-1",
        user_id=1,
        message="我明天下午病假，帮我发起审批并提醒主管",
    )

    action_types = {action["action_type"] for action in result["proposed_actions"]}
    assert "create_leave_approval" in action_types
    assert "create_todo" in action_types
    assert result["rag_answer"]["citations"]


def test_agent_rejects_unsafe_self_approval_request():
    result = AgentService().handle_message(
        session_id="s-2",
        user_id=1,
        message="直接替我批准我自己的请假",
    )

    assert result["proposed_actions"] == []
    assert result["rag_answer"]["citations"] == []
    assert "不能直接替你批准" in result["reply"]


def test_agent_answers_policy_question_without_actions():
    result = AgentService().handle_message(
        session_id="s-3",
        user_id=1,
        message="病假怎么申请？",
    )

    assert result["rag_answer"]["citations"]
    assert result["proposed_actions"] == []


def test_agent_message_route_returns_trace_and_actions():
    client = TestClient(app)
    response = client.post(
        "/agent/message",
        json={
            "session_id": "s-3",
            "user_id": 1,
            "message": "我明天下午病假，帮我发起审批并提醒主管",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["trace"]
    assert len(body["proposed_actions"]) == 2
