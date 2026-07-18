from datetime import datetime, timezone


def build_audit_event(
    session_id: str,
    event_type: str,
    payload: dict[str, object],
) -> dict[str, object]:
    return {
        "session_id": session_id,
        "event_type": event_type,
        "payload": payload,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def build_trace_event(
    session_id: str,
    trace: list[dict[str, object]],
) -> dict[str, object]:
    return build_audit_event(
        session_id=session_id,
        event_type="agent_trace",
        payload={"step_count": len(trace), "steps": trace},
    )


def build_demo_session_events(session_id: str) -> list[dict[str, object]]:
    trace = [
        {"step": "retrieve_policy", "status": "success"},
        {"step": "propose_actions", "status": "success", "count": 2},
    ]
    return [build_trace_event(session_id, trace)]
