from itertools import count

from app.domain.agent import AgentAction, AgentActionStatus
from app.repositories.actions import (
    create_proposed_action,
    get_action_by_action_id,
    update_action_status,
)
from app.services.approval_service import build_leave_approval_result
from app.services.audit_service import build_audit_event
from app.services.procurement_service import build_procurement_request_result
from app.services.todo_service import build_create_todo_result


_ACTION_SEQUENCE = count(1)


def build_create_leave_action(reason: str, requester_name: str) -> dict[str, object]:
    return {
        "action_type": "create_leave_approval",
        "summary": f"为 {requester_name} 创建病假审批",
        "payload": {
            "requester_name": requester_name,
            "reason": reason,
            "start_at": "2026-07-19T14:00:00+08:00",
            "end_at": "2026-07-19T18:00:00+08:00",
        },
        "requires_confirmation": True,
    }


def build_create_manager_todo_action() -> dict[str, object]:
    return {
        "action_type": "create_todo",
        "summary": "提醒主管审批病假申请",
        "payload": {
            "title": "审批 Alice Zhang 的病假申请",
            "description": "请确认病假时间和原因后完成审批。",
            "assignee_name": "Bob Li",
        },
        "requires_confirmation": True,
    }


def register_proposed_actions(
    session_id: str,
    actions: list[dict[str, object]],
    created_by: int | None = None,
) -> list[dict[str, object]]:
    registered_actions = []

    for index, action in enumerate(actions, start=1):
        action_id = _build_unique_action_id(
            session_id=session_id,
            action_index=index,
            action_type=str(action["action_type"]),
        )
        proposed_action = {
            **action,
            "action_id": action_id,
            "session_id": session_id,
            "status": "proposed",
            "execution_result": None,
            "audit_event": None,
            "created_by": created_by,
        }
        create_proposed_action(proposed_action)
        registered_actions.append(dict(proposed_action))

    return registered_actions


def _build_unique_action_id(
    session_id: str,
    action_index: int,
    action_type: str,
) -> str:
    while True:
        sequence_number = next(_ACTION_SEQUENCE)
        action_id = f"{session_id}-{sequence_number}-{action_index}-{action_type}"
        if get_action_by_action_id(action_id) is None:
            return action_id


def confirm_action(action_id: str) -> dict[str, object]:
    action = _get_action_or_raise(action_id)

    if action.status == AgentActionStatus.EXECUTED:
        return _action_to_response(action)
    if action.status == AgentActionStatus.REJECTED:
        raise ValueError("Rejected action cannot be confirmed")

    execution_result = _execute_action(_action_to_response(action))
    persisted_action = update_action_status(
        action_id=action_id,
        status=AgentActionStatus.EXECUTED,
        execution_result=execution_result,
    )
    audit_event = build_audit_event(
        session_id=action.session_id,
        event_type="action_executed",
        payload={
            "action_id": action_id,
            "action_type": action.action_type,
            "status": "executed",
        },
    )

    return _action_to_response(persisted_action, audit_event=audit_event)


def reject_action(action_id: str) -> dict[str, object]:
    action = _get_action_or_raise(action_id)

    if action.status == AgentActionStatus.EXECUTED:
        raise ValueError("Executed action cannot be rejected")
    if action.status == AgentActionStatus.REJECTED:
        return _action_to_response(action)

    persisted_action = update_action_status(
        action_id=action_id,
        status=AgentActionStatus.REJECTED,
        execution_result=None,
    )
    audit_event = build_audit_event(
        session_id=action.session_id,
        event_type="action_rejected",
        payload={
            "action_id": action_id,
            "action_type": action.action_type,
            "status": "rejected",
        },
    )

    return _action_to_response(persisted_action, audit_event=audit_event)


def _get_action_or_raise(action_id: str) -> AgentAction:
    action = get_action_by_action_id(action_id)
    if action is None:
        raise KeyError(action_id)
    return action


def _action_to_response(
    action: AgentAction,
    audit_event: dict[str, object] | None = None,
) -> dict[str, object]:
    return {
        "action_id": action.action_id,
        "session_id": action.session_id,
        "action_type": action.action_type,
        "summary": action.summary,
        "payload": action.payload,
        "requires_confirmation": action.requires_confirmation,
        "status": action.status,
        "execution_result": action.execution_result,
        "audit_event": audit_event,
        "created_by": action.created_by,
    }


def _execute_action(action: dict[str, object]) -> dict[str, object]:
    payload = action["payload"]
    if not isinstance(payload, dict):
        raise ValueError("Action payload must be an object")

    if action["action_type"] == "create_leave_approval":
        return build_leave_approval_result(
            requester_name=str(payload["requester_name"]),
            reason=str(payload["reason"]),
            start_at=str(payload["start_at"]),
            end_at=str(payload["end_at"]),
        )

    if action["action_type"] == "create_todo":
        return build_create_todo_result(
            title=str(payload["title"]),
            description=str(payload["description"]),
            assignee_name=str(payload["assignee_name"]),
        )

    if action["action_type"] == "create_procurement_request":
        return build_procurement_request_result({**payload, "action_id": action["action_id"]})

    raise ValueError(f"Unsupported action type: {action['action_type']}")
