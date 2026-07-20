import pytest
from sqlmodel import Session, select

from app.core.database import engine, reset_database
from app.domain.agent import AgentAction, AgentActionStatus
from app.domain.audit import AuditEvent
from app.domain.procurement import (
    ApprovalRole,
    ApprovalStep,
    ComplianceCheckResult,
    ComplianceSeverity,
    ProcurementRequest,
    ProcurementRequestDraft,
)
from app.repositories.actions import get_action_by_action_id
from app.services.action_service import confirm_action, register_proposed_actions
from app.services.procurement_service import build_create_procurement_action


def setup_function() -> None:
    reset_database()


def _ready_draft(
    *,
    item_name: str = "MacBook Pro",
    estimated_amount: int = 8999,
    vendor: str | None = "Apple Store",
    quote: str | None = "Q-2026-001",
    missing_fields: list[str] | None = None,
) -> ProcurementRequestDraft:
    return ProcurementRequestDraft(
        item_name=item_name,
        quantity=1,
        estimated_amount=estimated_amount,
        department="Engineering",
        business_purpose="Developer workstation replacement",
        vendor=vendor,
        quote=quote,
        requested_by="Alice Zhang",
        missing_fields=missing_fields or [],
    )


def _build_action(draft: ProcurementRequestDraft) -> list[dict[str, object]]:
    return register_proposed_actions(
        session_id="proc-action-ready",
        actions=[
            build_create_procurement_action(
                draft=draft,
                approval_chain=[
                    ApprovalStep(
                        role=ApprovalRole.DEPARTMENT_MANAGER,
                        reason="Business necessity and department budget",
                        approver_id=4,
                        approver_name="Frank Chen",
                    )
                ],
                compliance_results=[
                    ComplianceCheckResult(
                        rule_id="procurement.amount_threshold",
                        severity=ComplianceSeverity.PASS,
                        message="采购金额低于 10000 元，部门负责人审批即可。",
                        evidence=["采购金额低于 10000 元时，由部门负责人审批。"],
                        required_fields=[],
                        suggested_next_step="生成部门负责人审批节点。",
                    )
                ],
                requester_user_id=1,
                requested_by=draft.requested_by,
                department_id=1,
            )
        ],
        created_by=1,
    )


def _replace_persisted_draft_field(
    action_id: str,
    field_name: str,
    value: object,
) -> None:
    with Session(engine) as session:
        action = session.exec(
            select(AgentAction).where(AgentAction.action_id == action_id)
        ).one()
        payload = dict(action.payload)
        draft = dict(payload["draft"])
        draft[field_name] = value
        payload["draft"] = draft
        action.payload = payload
        session.add(action)
        session.commit()


def _replace_persisted_approval_chain(
    action_id: str,
    approval_chain: list[dict[str, object]],
) -> None:
    with Session(engine) as session:
        action = session.exec(
            select(AgentAction).where(AgentAction.action_id == action_id)
        ).one()
        payload = dict(action.payload)
        payload["approval_chain"] = approval_chain
        action.payload = payload
        session.add(action)
        session.commit()


def _assert_confirmation_is_blocked(
    action_id: str,
    expected_message: str = "vendor and quote",
) -> dict[str, object]:
    result = confirm_action(action_id)

    assert result["status"] == "blocked"
    assert result["execution_result"]["status"] == "blocked"
    assert expected_message in result["execution_result"]["reason"]
    assert result["audit_event"]["event_type"] == "action_blocked"

    stored_action = get_action_by_action_id(action_id)
    assert stored_action is not None
    assert stored_action.status == AgentActionStatus.BLOCKED
    assert stored_action.execution_result["status"] == "blocked"
    assert expected_message in stored_action.execution_result["reason"]

    with Session(engine) as session:
        audit_event = session.exec(
            select(AuditEvent).where(AuditEvent.event_type == "action_blocked")
        ).one()

    assert audit_event.payload["action_id"] == action_id
    return result


def test_ready_procurement_action_executes_to_submitted_for_approval() -> None:
    draft = _ready_draft()
    actions = _build_action(draft)

    result = confirm_action(actions[0]["action_id"])

    assert result["status"] == "executed"
    execution_result = result["execution_result"]
    assert execution_result["request_type"] == "procurement"
    assert execution_result["status"] == "submitted_for_approval"
    assert execution_result["approval_chain"][0]["role"] == "department_manager"
    assert execution_result["approval_chain"][0]["approver_id"] is not None
    assert execution_result["approval_chain"][0]["approver_name"]
    assert execution_result["item_name"] == "MacBook Pro"
    assert execution_result["estimated_amount"] == 8999
    assert execution_result["requester_user_id"] == 1
    assert execution_result["requested_by"] == "Alice Zhang"

    with Session(engine) as session:
        procurement_request = session.exec(select(ProcurementRequest)).one()

    assert procurement_request.request_id == execution_result["request_id"]
    assert procurement_request.status == "submitted_for_approval"


def test_procurement_request_id_is_unique_per_action() -> None:
    first_actions = _build_action(
        _ready_draft(
            item_name="笔记本电脑",
            estimated_amount=60000,
            vendor="Apple Store",
            quote="Q-2026-001",
        )
    )
    second_actions = _build_action(
        _ready_draft(
            item_name="办公椅",
            estimated_amount=60000,
            vendor="办公家具供应商",
            quote="Q-2026-002",
        )
    )

    first_result = confirm_action(first_actions[0]["action_id"])
    second_result = confirm_action(second_actions[0]["action_id"])

    assert first_result["execution_result"]["request_id"] != (
        second_result["execution_result"]["request_id"]
    )


@pytest.mark.parametrize(
    ("vendor", "quote", "missing_fields"),
    [
        (None, "Q-2026-001", ["vendor"]),
        ("Apple Store", None, ["quote"]),
        (None, None, ["vendor", "quote"]),
    ],
)
def test_procurement_action_with_missing_vendor_or_quote_is_blocked_on_confirmation(
    vendor: str | None,
    quote: str | None,
    missing_fields: list[str],
) -> None:
    actions = _build_action(
        _ready_draft(
            item_name="Office Chairs",
            estimated_amount=3200,
            vendor=vendor,
            quote=quote,
            missing_fields=missing_fields,
        )
    )

    _assert_confirmation_is_blocked(actions[0]["action_id"])


@pytest.mark.parametrize(
    ("field_name", "malformed_value"),
    [
        ("item_name", None),
        ("quantity", None),
        ("estimated_amount", None),
        ("department", ""),
        ("business_purpose", "  "),
    ],
)
def test_procurement_action_with_missing_core_fields_is_blocked_on_confirmation(
    field_name: str,
    malformed_value: object,
) -> None:
    actions = _build_action(_ready_draft())
    action_id = actions[0]["action_id"]
    _replace_persisted_draft_field(action_id, field_name, malformed_value)

    _assert_confirmation_is_blocked(
        action_id,
        expected_message="complete core fields",
    )


@pytest.mark.parametrize(
    ("vendor", "quote"),
    [
        ("", "Q-2026-001"),
        ("Apple Store", "  "),
        ("", "  "),
    ],
)
def test_procurement_action_blocks_when_actual_vendor_or_quote_is_blank_even_if_missing_fields_are_stale(
    vendor: str,
    quote: str,
) -> None:
    actions = _build_action(
        _ready_draft(
            item_name="Office Chairs",
            estimated_amount=3200,
            vendor=vendor,
            quote=quote,
            missing_fields=[],
        )
    )

    _assert_confirmation_is_blocked(actions[0]["action_id"])


@pytest.mark.parametrize(
    ("field_name", "malformed_value"),
    [
        ("vendor", []),
        ("quote", 0),
    ],
)
def test_procurement_action_blocks_malformed_vendor_or_quote_values(
    field_name: str,
    malformed_value: object,
) -> None:
    actions = _build_action(_ready_draft())
    action_id = actions[0]["action_id"]
    _replace_persisted_draft_field(action_id, field_name, malformed_value)

    _assert_confirmation_is_blocked(action_id)


@pytest.mark.parametrize(
    ("approval_chain", "expected_message"),
    [
        ([], "approval chain"),
        (
            [
                {
                    "role": "department_manager",
                    "reason": "Missing concrete approver",
                }
            ],
            "concrete approver",
        ),
        (
            [
                {
                    "role": "department_manager",
                    "reason": "Payload was tampered into self approval",
                    "approver_id": 1,
                    "approver_name": "Alice Zhang",
                }
            ],
            "independent approver",
        ),
    ],
)
def test_procurement_action_blocks_unsafe_approval_chain_before_persistence(
    approval_chain: list[dict[str, object]],
    expected_message: str,
) -> None:
    actions = _build_action(_ready_draft())
    action_id = actions[0]["action_id"]
    _replace_persisted_approval_chain(action_id, approval_chain)

    result = _assert_confirmation_is_blocked(action_id, expected_message)

    assert result["execution_result"]["status"] == "blocked"
    with Session(engine) as session:
        assert session.exec(select(ProcurementRequest)).all() == []
