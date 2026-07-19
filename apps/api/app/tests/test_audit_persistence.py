from fastapi.testclient import TestClient

from app.core.database import reset_database
from app.main import app
from app.services.audit_service import build_audit_event


def setup_function() -> None:
    reset_database()


def test_build_audit_event_persists_event():
    build_audit_event(
        session_id="audit-persist-1",
        event_type="tool_call",
        payload={"tool": "query_policy", "status": "success"},
    )

    client = TestClient(app)
    response = client.get("/audit/sessions/audit-persist-1/events")

    assert response.status_code == 200
    body = response.json()
    assert body["events"][0]["event_type"] == "tool_call"
    assert body["events"][0]["payload"]["tool"] == "query_policy"
