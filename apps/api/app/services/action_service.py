from copy import deepcopy
from itertools import count

from app.services.approval_service import build_leave_approval_result
from app.services.audit_service import build_audit_event
from app.services.todo_service import build_create_todo_result


_ACTION_STORE: dict[str, dict[str, object]] = {}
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
) -> list[dict[str, object]]:
    registered_actions = []

    for index, action in enumerate(actions, start=1):
        action_id = f"{session_id}-{next(_ACTION_SEQUENCE)}-{index}-{action['action_type']}"
        proposed_action = {
            **action,
            "action_id": action_id,
            "session_id": session_id,
            "status": "proposed",
            "execution_result": None,
            "audit_event": None,
        }
        _ACTION_STORE[action_id] = deepcopy(proposed_action)
        registered_actions.append(deepcopy(proposed_action))

    return registered_actions


def confirm_action(action_id: str) -> dict[str, object]:
    action = _get_action_or_raise(action_id)

    if action["status"] == "executed":
        return deepcopy(action)
    if action["status"] == "rejected":
        raise ValueError("Rejected action cannot be confirmed")

    execution_result = _execute_action(action)
    action["status"] = "executed"
    action["execution_result"] = execution_result
    action["audit_event"] = build_audit_event(
        session_id=str(action["session_id"]),
        event_type="action_executed",
        payload={
            "action_id": action_id,
            "action_type": action["action_type"],
            "status": "executed",
        },
    )
    _ACTION_STORE[action_id] = deepcopy(action)

    return deepcopy(action)


def reject_action(action_id: str) -> dict[str, object]:
    action = _get_action_or_raise(action_id)

    if action["status"] == "executed":
        raise ValueError("Executed action cannot be rejected")
    if action["status"] == "rejected":
        return deepcopy(action)

    action["status"] = "rejected"
    action["execution_result"] = None
    action["audit_event"] = build_audit_event(
        session_id=str(action["session_id"]),
        event_type="action_rejected",
        payload={
            "action_id": action_id,
            "action_type": action["action_type"],
            "status": "rejected",
        },
    )
    _ACTION_STORE[action_id] = deepcopy(action)

    return deepcopy(action)


def _get_action_or_raise(action_id: str) -> dict[str, object]:
    try:
        return deepcopy(_ACTION_STORE[action_id])
    except KeyError:
        raise KeyError(action_id) from None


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

    raise ValueError(f"Unsupported action type: {action['action_type']}")
