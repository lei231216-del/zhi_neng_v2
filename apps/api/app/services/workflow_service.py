import re

from app.domain.procurement import WorkflowAnalysisResult, WorkflowType
from app.repositories.users import get_demo_user_by_id
from app.services.action_service import register_proposed_actions
from app.services.audit_service import build_trace_event
from app.services.procurement_compliance import (
    evaluate_procurement_compliance,
    plan_procurement_approval_chain,
)
from app.services.procurement_extractor import extract_procurement_request
from app.services.procurement_service import build_create_procurement_action
from app.services.rag_service import RagService
from app.services.workflow_instance_service import persist_workflow_analysis


class WorkflowAnalysisService:
    def analyze(
        self,
        session_id: str,
        user_id: int,
        message: str,
        workflow_type: str | None = None,
    ) -> WorkflowAnalysisResult:
        analyzed_workflow_type = _classify_workflow(message, workflow_type)
        if analyzed_workflow_type != WorkflowType.PROCUREMENT_REQUEST:
            raise ValueError("Only procurement workflow analysis is supported")

        requested_by, department_id = _resolve_requester(user_id)
        draft = extract_procurement_request(message=message, requested_by=requested_by)
        rag_answer = RagService().query_policy(f"{message} 采购 预算 IT设备 审批 金额")
        compliance_results = evaluate_procurement_compliance(
            draft,
            requester_user_id=user_id,
            department_id=department_id,
        )
        approval_chain = plan_procurement_approval_chain(
            draft,
            compliance_results,
            requester_user_id=user_id,
            department_id=department_id,
        )
        proposed_actions = register_proposed_actions(
            session_id=session_id,
            actions=[
                build_create_procurement_action(
                    draft=draft,
                    approval_chain=approval_chain,
                    compliance_results=compliance_results,
                    requester_user_id=user_id,
                    requested_by=requested_by,
                    department_id=department_id,
                )
            ],
            created_by=user_id,
        )
        workflow_id = f"wf-{proposed_actions[0]['action_id']}"
        trace = [
            {
                "step": "classify_intent",
                "status": "success",
                "workflow_type": analyzed_workflow_type,
            },
            {
                "step": "extract_fields",
                "status": "success",
                "missing_fields": draft.missing_fields,
            },
            {
                "step": "retrieve_policy",
                "status": "success",
                "citation_count": len(rag_answer.citations),
            },
            {
                "step": "run_compliance",
                "status": "success",
                "rule_count": len(compliance_results),
            },
            {
                "step": "plan_approval_chain",
                "status": "success",
                "approval_count": len(approval_chain),
            },
            {"step": "propose_actions", "status": "success", "count": len(proposed_actions)},
            {"step": "persist_workflow", "status": "success", "count": 1},
        ]
        audit_events = [build_trace_event(session_id, trace)]
        result = WorkflowAnalysisResult(
            workflow_id=workflow_id,
            workflow_type=analyzed_workflow_type,
            session_id=session_id,
            user_id=user_id,
            draft=draft,
            rag_answer=rag_answer.model_dump(),
            citations=rag_answer.citations,
            compliance_results=compliance_results,
            approval_chain=approval_chain,
            proposed_actions=proposed_actions,
            trace=trace,
            audit_events=audit_events,
        )
        persist_workflow_analysis(result)
        return result


def _classify_workflow(
    message: str,
    requested_workflow_type: str | None = None,
) -> WorkflowType:
    if requested_workflow_type is not None:
        requested_type = WorkflowType(requested_workflow_type)
        if requested_type != WorkflowType.PROCUREMENT_REQUEST:
            return requested_type
        if _has_procurement_action_intent(message):
            return requested_type
        return WorkflowType.REIMBURSEMENT_REQUEST

    if _has_procurement_action_intent(message):
        return WorkflowType.PROCUREMENT_REQUEST
    return WorkflowType.REIMBURSEMENT_REQUEST


def _has_procurement_action_intent(message: str) -> bool:
    procurement_topic_terms = [
        "采购",
        "购买",
        "买",
        "供应商",
        "报价",
        "MacBook",
        "电脑",
        "笔记本",
        "IT设备",
        "设备",
    ]
    if not any(term in message for term in procurement_topic_terms):
        return False

    has_request_shape = _has_procurement_request_shape(message)
    if _is_policy_question(message) and not _has_explicit_procurement_execution_intent(
        message
    ):
        return False

    has_action_intent = any(
        term in message
        for term in [
            "帮我",
            "想采购",
            "想购买",
            "想买",
            "想申请",
            "想提交",
            "想发起",
            "想办理",
            "发起",
            "创建",
            "提交",
            "走流程",
            "走采购流程",
            "办理",
            "申请",
            "需要采购",
        ]
    )

    return has_action_intent or has_request_shape


def _has_explicit_procurement_execution_intent(message: str) -> bool:
    execution_terms = [
        "帮我发起",
        "帮我创建",
        "帮我提交",
        "帮我办理",
        "帮我走",
        "请帮我发起",
        "请帮我创建",
        "请帮我提交",
        "请帮我办理",
        "请帮我走",
        "替我发起",
        "替我创建",
        "替我提交",
        "替我办理",
        "帮忙发起",
        "帮忙创建",
        "帮忙提交",
        "帮忙办理",
    ]
    return any(term in message for term in execution_terms)


def _has_procurement_request_shape(message: str) -> bool:
    if re.search(r"(?:采购|购买|买)\s*\d+(?:\.\d+)?\s*[台个件套部批]?", message):
        return True

    return bool(
        re.search(r"(?:采购|购买|买).*(?:预算|金额)\s*\d+(?:\.\d+)?\s*(?:万|元)?", message)
    )


def _is_policy_question(message: str) -> bool:
    policy_question_terms = [
        "了解",
        "咨询",
        "请问",
        "问",
        "制度是什么",
        "是什么",
        "怎么规定",
        "哪些制度",
        "需要哪些审批",
        "什么流程",
    ]
    return any(term in message for term in policy_question_terms)


def _resolve_requester(user_id: int) -> tuple[str, int | None]:
    user = get_demo_user_by_id(user_id)
    if user is None:
        return f"User {user_id}", None

    department_id = user["department_id"]
    return str(user["display_name"]), (
        int(department_id) if department_id is not None else None
    )
