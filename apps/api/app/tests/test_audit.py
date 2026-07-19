from fastapi.testclient import TestClient

from app.main import app
from app.services.audit_service import build_audit_event, build_trace_event


def test_build_audit_event_records_tool_name_and_duration():
    event = build_audit_event(
        session_id="s-1",
        event_type="tool_call",
        payload={"tool": "query_policy", "duration_ms": 123, "status": "success"},
    )

    assert event["session_id"] == "s-1"
    assert event["payload"]["tool"] == "query_policy"
    assert event["payload"]["duration_ms"] == 123


def test_build_trace_event_records_step_count():
    event = build_trace_event(
        session_id="s-1",
        trace=[
            {"step": "retrieve_policy", "status": "success"},
            {"step": "propose_actions", "status": "success", "count": 2},
        ],
    )

    assert event["event_type"] == "agent_trace"
    assert event["payload"]["step_count"] == 2


def test_audit_session_route_returns_trace_events():
    client = TestClient(app)
    response = client.get("/audit/sessions/demo-fallback/events")

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == "demo-fallback"
    assert body["events"][0]["event_type"] == "agent_trace"


def test_agent_response_includes_audit_events_for_trace():
    client = TestClient(app)
    response = client.post(
        "/agent/message",
        json={
            "session_id": "s-2",
            "user_id": 1,
            "message": "我明天下午病假，帮我发起审批并提醒主管",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["audit_events"][0]["event_type"] == "agent_trace"
    assert body["audit_events"][0]["payload"]["step_count"] == len(body["trace"])
