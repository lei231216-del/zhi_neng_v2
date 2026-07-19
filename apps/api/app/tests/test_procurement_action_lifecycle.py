import pytest

from app.core.database import reset_database
from app.domain.procurement import (
    ApprovalRole,
    ApprovalStep,
    ComplianceCheckResult,
    ComplianceSeverity,
    ProcurementRequestDraft,
)
from app.repositories.actions import get_action_by_action_id
from app.services.action_service import confirm_action, register_proposed_actions
from app.services.procurement_service import build_create_procurement_action


def setup_function() -> None:
    reset_database()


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


def test_ready_procurement_action_executes_to_submitted_for_approval() -> None:
    draft = ProcurementRequestDraft(
        item_name="MacBook Pro",
        quantity=1,
        estimated_amount=8999,
        department="Engineering",
        business_purpose="Developer workstation replacement",
        vendor="Apple Store",
        quote="Q-2026-001",
        requested_by="Alice Zhang",
        missing_fields=[],
    )
    actions = _build_action(draft)

    result = confirm_action(actions[0]["action_id"])

    assert result["status"] == "executed"
    execution_result = result["execution_result"]
    assert execution_result["request_type"] == "procurement"
    assert execution_result["status"] == "submitted_for_approval"
    assert execution_result["approval_chain"][0]["role"] == "department_manager"
    assert execution_result["item_name"] == "MacBook Pro"
    assert execution_result["estimated_amount"] == 8999
    assert execution_result["requester_user_id"] == 1
    assert execution_result["requested_by"] == "Alice Zhang"


def test_procurement_action_with_missing_vendor_or_quote_is_blocked_on_confirmation() -> None:
    draft = ProcurementRequestDraft(
        item_name="Office Chairs",
        quantity=4,
        estimated_amount=3200,
        department="Operations",
        business_purpose="Replace broken chairs",
        vendor=None,
        quote=None,
        requested_by="Alice Zhang",
        missing_fields=["vendor", "quote"],
    )
    actions = _build_action(draft)

    with pytest.raises(ValueError, match="vendor and quote"):
        confirm_action(actions[0]["action_id"])

    stored_action = get_action_by_action_id(actions[0]["action_id"])
    assert stored_action is not None
    assert stored_action.status == "proposed"
    assert stored_action.execution_result is None


def test_procurement_action_blocks_when_actual_vendor_or_quote_is_blank_even_if_missing_fields_are_stale() -> None:
    draft = ProcurementRequestDraft(
        item_name="Office Chairs",
        quantity=4,
        estimated_amount=3200,
        department="Operations",
        business_purpose="Replace broken chairs",
        vendor="",
        quote="  ",
        requested_by="Alice Zhang",
        missing_fields=[],
    )
    actions = _build_action(draft)

    with pytest.raises(ValueError, match="vendor and quote"):
        confirm_action(actions[0]["action_id"])

    stored_action = get_action_by_action_id(actions[0]["action_id"])
    assert stored_action is not None
    assert stored_action.status == "proposed"
    assert stored_action.execution_result is None
