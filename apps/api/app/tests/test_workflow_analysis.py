import pytest
from sqlmodel import Session, select

from app.core.database import reset_database
from app.core.database import engine
from app.domain.agent import AgentAction
from app.domain.audit import AuditEvent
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
    assert all(step.approver_id is not None for step in result.approval_chain)
    assert all(step.approver_name for step in result.approval_chain)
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
        "persist_workflow",
    ]
    assert result.audit_events[0]["event_type"] == "agent_trace"


def test_policy_question_is_rejected_without_registering_action():
    with pytest.raises(ValueError):
        WorkflowAnalysisService().analyze(
            session_id="policy-question-1",
            user_id=1,
            message="预算制度是什么？",
        )

    with Session(engine) as session:
        actions = session.exec(select(AgentAction)).all()

    assert actions == []


def test_procurement_policy_question_is_rejected_without_registering_action():
    with pytest.raises(ValueError):
        WorkflowAnalysisService().analyze(
            session_id="procurement-policy-question-1",
            user_id=1,
            message="采购制度是什么？",
        )

    with Session(engine) as session:
        actions = session.exec(select(AgentAction)).all()

    assert actions == []


@pytest.mark.parametrize(
    "message",
    [
        "我想了解采购制度是什么？",
        "我想咨询采购制度是什么？",
        "我想了解采购 3 台电脑需要哪些审批？",
        "我想咨询采购 3 台电脑需要哪些审批？",
        "我想咨询一下，我想采购 3 台电脑需要哪些审批？",
        "请问我想采购 3 台电脑需要哪些审批？",
        "请问采购 3 台电脑需要哪些审批？",
    ],
)
def test_procurement_consultation_question_is_rejected_without_side_effects(message):
    with pytest.raises(ValueError):
        WorkflowAnalysisService().analyze(
            session_id="procurement-consultation-question-1",
            user_id=1,
            message=message,
        )

    with Session(engine) as session:
        actions = session.exec(select(AgentAction)).all()
        audit_events = session.exec(select(AuditEvent)).all()

    assert actions == []
    assert audit_events == []


def test_analyze_procurement_request_persists_requester_identity():
    result = WorkflowAnalysisService().analyze(
        session_id="proc-flow-identity",
        user_id=2,
        message="我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
    )

    stored_action = get_action_by_action_id(result.proposed_actions[0]["action_id"])

    assert result.draft.requested_by == "Bob Li"
    assert stored_action is not None
    assert stored_action.created_by == 2
    assert stored_action.payload["requester_user_id"] == 2
    assert stored_action.payload["requested_by"] == "Bob Li"
    assert stored_action.payload["department_id"] == 1
    assert stored_action.payload["draft"]["requested_by"] == "Bob Li"
