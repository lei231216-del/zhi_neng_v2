from fastapi.testclient import TestClient

from app.main import app


def test_agent_tools_route_returns_registered_action_tools() -> None:
    client = TestClient(app)

    response = client.get("/agent/tools")

    assert response.status_code == 200
    body = response.json()
    tool_ids = {tool["tool_id"] for tool in body}
    assert {
        "create_leave_approval",
        "create_todo",
        "create_procurement_request",
    }.issubset(tool_ids)
    procurement_tool = next(
        tool for tool in body if tool["tool_id"] == "create_procurement_request"
    )
    assert procurement_tool["requires_confirmation"] is True
    assert "draft.vendor" in procurement_tool["required_fields"]
    assert procurement_tool["risk_level"] == "high"
