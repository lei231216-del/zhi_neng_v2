from datetime import datetime

from sqlmodel import Session

from app.core.database import create_db_and_tables, engine
from app.domain.approvals import Approval, ApprovalType
from app.repositories.users import (
    ensure_demo_user_exists,
    get_demo_user_by_display_name,
    resolve_demo_approver_for_role,
)


def build_leave_approval_result(
    requester_name: str,
    reason: str,
    start_at: str | None,
    end_at: str | None,
) -> dict[str, object]:
    create_db_and_tables()
    requester = get_demo_user_by_display_name(requester_name)
    requester_id = int(requester["id"]) if requester is not None else 999
    department_id = (
        int(requester["department_id"])
        if requester is not None and requester["department_id"] is not None
        else None
    )
    approver = resolve_demo_approver_for_role(
        role="department_manager",
        requester_user_id=requester_id,
        department_id=department_id,
    )
    approver_id = int(approver["id"]) if approver is not None else None

    ensure_demo_user_exists(requester_id)
    if approver_id is not None:
        ensure_demo_user_exists(approver_id)

    with Session(engine) as session:
        approval = Approval(
            requester_id=requester_id,
            approver_id=approver_id,
            approval_type=ApprovalType.LEAVE,
            title=f"{requester_name} 的请假审批",
            reason=reason,
            start_at=_parse_datetime(start_at),
            end_at=_parse_datetime(end_at),
        )
        session.add(approval)
        session.commit()
        session.refresh(approval)

    return {
        "id": approval.id,
        "approval_type": "leave",
        "requester_id": requester_id,
        "requester_name": requester_name,
        "approver_id": approver_id,
        "approver_name": approver["display_name"] if approver is not None else None,
        "reason": reason,
        "start_at": start_at,
        "end_at": end_at,
        "status": approval.status,
    }


def _parse_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value)
