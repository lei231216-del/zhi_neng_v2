from datetime import datetime, timezone

from app.domain.audit import AuditEvent
from app.repositories.audit import create_audit_event, list_audit_events


def build_audit_event(
    session_id: str,
    event_type: str,
    payload: dict[str, object],
    actor_id: int | None = None,
    persist: bool = True,
) -> dict[str, object]:
    event = {
        "session_id": session_id,
        "event_type": event_type,
        "actor_id": actor_id,
        "payload": payload,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if persist:
        persisted_event = create_audit_event(
            session_id=session_id,
            event_type=event_type,
            payload=payload,
            actor_id=actor_id,
        )
        event["created_at"] = persisted_event.created_at.isoformat()
    return event


def build_trace_event(
    session_id: str,
    trace: list[dict[str, object]],
    actor_id: int | None = None,
    persist: bool = True,
) -> dict[str, object]:
    return build_audit_event(
        session_id=session_id,
        event_type="agent_trace",
        payload={"step_count": len(trace), "steps": trace},
        actor_id=actor_id,
        persist=persist,
    )


def build_demo_session_events(session_id: str) -> list[dict[str, object]]:
    persisted_events = list_session_events(session_id)
    if persisted_events:
        return persisted_events

    trace = [
        {"step": "retrieve_policy", "status": "success"},
        {"step": "propose_actions", "status": "success", "count": 2},
    ]
    return [build_trace_event(session_id, trace, persist=False)]


def list_session_events(session_id: str) -> list[dict[str, object]]:
    return [_event_to_dict(event) for event in list_audit_events(session_id)]


def _event_to_dict(event: AuditEvent) -> dict[str, object]:
    return {
        "session_id": event.session_id,
        "event_type": event.event_type,
        "actor_id": event.actor_id,
        "payload": event.payload,
        "created_at": event.created_at.isoformat(),
    }
