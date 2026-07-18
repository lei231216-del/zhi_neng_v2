from fastapi import APIRouter

from app.services.audit_service import build_demo_session_events


router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/sessions/{session_id}/events")
def session_events(session_id: str) -> dict[str, object]:
    return {
        "session_id": session_id,
        "events": build_demo_session_events(session_id),
    }
