from itertools import count

import pytest
from app.core.database import reset_database
from app.repositories.actions import get_action_by_action_id
from app.services import action_service
from app.services.action_service import confirm_action, register_proposed_actions
from sqlmodel import Session, select

from app.core.database import engine
from app.domain.approvals import Approval


def setup_function() -> None:
    reset_database()


def test_register_proposed_actions_persists_action():
    actions = register_proposed_actions(
        session_id="persist-action-1",
        actions=[
            {
                "action_type": "create_todo",
                "summary": "提醒主管审批病假申请",
                "payload": {
                    "title": "审批 Alice Zhang 的病假申请",
                    "description": "请确认病假时间和原因后完成审批。",
                    "assignee_name": "Bob Li",
                },
                "requires_confirmation": True,
            }
        ],
        created_by=1,
    )

    stored_action = get_action_by_action_id(actions[0]["action_id"])

    assert stored_action is not None
    assert stored_action.status == "proposed"
    assert stored_action.payload["title"] == "审批 Alice Zhang 的病假申请"


def test_confirm_action_updates_persisted_status_and_result():
    actions = register_proposed_actions(
        session_id="persist-action-2",
        actions=[
            {
                "action_type": "create_leave_approval",
                "summary": "为 Alice Zhang 创建病假审批",
                "payload": {
                    "requester_name": "Alice Zhang",
                    "reason": "病假",
                    "start_at": "2026-07-19T14:00:00+08:00",
                    "end_at": "2026-07-19T18:00:00+08:00",
                },
                "requires_confirmation": True,
            }
        ],
        created_by=1,
    )

    confirmed_action = confirm_action(actions[0]["action_id"], actor_id=1)
    stored_action = get_action_by_action_id(actions[0]["action_id"])

    assert confirmed_action["status"] == "executed"
    assert stored_action is not None
    assert stored_action.status == "executed"
    assert stored_action.execution_result["approval_type"] == "leave"

    with Session(engine) as session:
        approval = session.exec(select(Approval)).one()

    assert approval.id == stored_action.execution_result["id"]
    assert approval.requester_id == 1
    assert approval.approver_id is not None


def test_confirm_action_rejects_actor_who_did_not_create_action():
    actions = register_proposed_actions(
        session_id="persist-action-owner",
        actions=[
            {
                "action_type": "create_todo",
                "summary": "提醒主管审批病假申请",
                "payload": {
                    "title": "审批 Alice Zhang 的病假申请",
                    "description": "请确认病假时间和原因后完成审批。",
                    "assignee_name": "Bob Li",
                },
                "requires_confirmation": True,
            }
        ],
        created_by=1,
    )

    with pytest.raises(PermissionError, match="creator"):
        confirm_action(actions[0]["action_id"], actor_id=2)


def test_register_proposed_actions_skips_existing_id_after_process_restart(monkeypatch):
    action = {
        "action_type": "create_todo",
        "summary": "提醒主管审批病假申请",
        "payload": {
            "title": "审批 Alice Zhang 的病假申请",
            "description": "请确认病假时间和原因后完成审批。",
            "assignee_name": "Bob Li",
        },
        "requires_confirmation": True,
    }
    monkeypatch.setattr(action_service, "_ACTION_SEQUENCE", count(1))
    first_actions = register_proposed_actions(
        session_id="persist-restart-1",
        actions=[action],
    )
    monkeypatch.setattr(action_service, "_ACTION_SEQUENCE", count(1))

    second_actions = register_proposed_actions(
        session_id="persist-restart-1",
        actions=[action],
    )

    assert second_actions[0]["action_id"] != first_actions[0]["action_id"]
    assert get_action_by_action_id(second_actions[0]["action_id"]) is not None
