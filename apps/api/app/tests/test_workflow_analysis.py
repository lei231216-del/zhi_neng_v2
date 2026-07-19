from app.core.database import reset_database
from app.domain.procurement import ApprovalRole, WorkflowType
from app.repositories.actions import get_action_by_action_id
from app.services.workflow_service import WorkflowAnalysisService


def setup_function() -> None:
    reset_database()


def test_analyze_procurement_request_returns_compliance_chain_and_registered_action():
    result = WorkflowAnalysisService().analyze(
        session_id="proc-flow-1",
        user_id=1,
        message="我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
    )

    assert result.workflow_type == WorkflowType.PROCUREMENT_REQUEST
    assert result.draft.item_name == "MacBook Pro"
    assert result.draft.estimated_amount == 60000
    assert result.citations
    assert [step.role for step in result.approval_chain] == [
        ApprovalRole.DEPARTMENT_MANAGER,
        ApprovalRole.FINANCE_REVIEWER,
        ApprovalRole.PROCUREMENT_REVIEWER,
        ApprovalRole.GENERAL_MANAGER,
    ]
    assert result.proposed_actions[0]["action_type"] == "create_procurement_request"
    assert result.proposed_actions[0]["status"] == "proposed"
    assert get_action_by_action_id(result.proposed_actions[0]["action_id"]) is not None
    assert [step["step"] for step in result.trace] == [
        "classify_intent",
        "extract_fields",
        "retrieve_policy",
        "run_compliance",
        "plan_approval_chain",
        "propose_actions",
    ]
    assert result.audit_events[0]["event_type"] == "agent_trace"
