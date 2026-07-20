from itertools import count

from app.domain.agent import AgentAction, AgentActionStatus
from app.repositories.actions import (
    create_proposed_action,
    get_action_by_action_id,
    update_action_status,
)
from app.repositories.users import ensure_demo_user_exists
from app.services.audit_service import build_audit_event
from app.services.tool_registry import execute_registered_tool
from app.services.workflow_instance_service import (
    mark_workflows_for_action_blocked,
    sync_workflows_for_action_status,
)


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


def confirm_action(action_id: str, actor_id: int) -> dict[str, object]:
    action = _get_action_or_raise(action_id)
    _authorize_action_actor(action, actor_id=actor_id)

    if action.status == AgentActionStatus.EXECUTED:
        return _action_to_response(action)
    if action.status == AgentActionStatus.REJECTED:
        raise ValueError("Rejected action cannot be confirmed")
    if action.status == AgentActionStatus.BLOCKED:
        return _action_to_response(action)

    try:
        execution_result = _execute_action(_action_to_response(action))
    except ValueError as exc:
        blocked_result = {"status": "blocked", "reason": str(exc)}
        persisted_action = update_action_status(
            action_id=action_id,
            status=AgentActionStatus.BLOCKED,
            execution_result=blocked_result,
        )
        mark_workflows_for_action_blocked(action_id)
        audit_event = build_audit_event(
            session_id=action.session_id,
            event_type="action_blocked",
            actor_id=actor_id,
            payload={
                "action_id": action_id,
                "action_type": action.action_type,
                "status": "blocked",
                "reason": str(exc),
            },
        )
        return _action_to_response(persisted_action, audit_event=audit_event)
    persisted_action = update_action_status(
        action_id=action_id,
        status=AgentActionStatus.EXECUTED,
        execution_result=execution_result,
    )
    sync_workflows_for_action_status(action_id, AgentActionStatus.EXECUTED)
    audit_event = build_audit_event(
        session_id=action.session_id,
        event_type="action_executed",
        actor_id=actor_id,
        payload={
            "action_id": action_id,
            "action_type": action.action_type,
            "status": "executed",
        },
    )

    return _action_to_response(persisted_action, audit_event=audit_event)


def reject_action(action_id: str, actor_id: int) -> dict[str, object]:
    action = _get_action_or_raise(action_id)
    _authorize_action_actor(action, actor_id=actor_id)

    if action.status == AgentActionStatus.EXECUTED:
        raise ValueError("Executed action cannot be rejected")
    if action.status == AgentActionStatus.REJECTED:
        return _action_to_response(action)
    if action.status == AgentActionStatus.BLOCKED:
        return _action_to_response(action)

    persisted_action = update_action_status(
        action_id=action_id,
        status=AgentActionStatus.REJECTED,
        execution_result=None,
    )
    sync_workflows_for_action_status(action_id, AgentActionStatus.REJECTED)
    audit_event = build_audit_event(
        session_id=action.session_id,
        event_type="action_rejected",
        actor_id=actor_id,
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


def _authorize_action_actor(action: AgentAction, actor_id: int) -> None:
    if isinstance(actor_id, bool) or actor_id <= 0:
        raise PermissionError("Action mutation requires a valid actor")
    ensure_demo_user_exists(actor_id)
    if action.created_by is None:
        raise PermissionError("Action requires a creator before confirmation")
    if action.created_by != actor_id:
        raise PermissionError("Only the action creator can confirm or reject this action")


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
    return execute_registered_tool(action)
