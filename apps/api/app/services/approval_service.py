def build_leave_approval_result(
    requester_name: str,
    reason: str,
    start_at: str | None,
    end_at: str | None,
) -> dict[str, object]:
    return {
        "id": 2001,
        "approval_type": "leave",
        "requester_name": requester_name,
        "reason": reason,
        "start_at": start_at,
        "end_at": end_at,
        "status": "waiting",
    }
