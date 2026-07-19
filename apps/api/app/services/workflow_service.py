from app.domain.procurement import WorkflowAnalysisResult, WorkflowType
from app.services.action_service import register_proposed_actions
from app.services.audit_service import build_trace_event
from app.services.procurement_compliance import (
    evaluate_procurement_compliance,
    plan_procurement_approval_chain,
)
from app.services.procurement_extractor import extract_procurement_request
from app.services.procurement_service import build_create_procurement_action
from app.services.rag_service import RagService


class WorkflowAnalysisService:
    def analyze(
        self,
        session_id: str,
        user_id: int,
        message: str,
    ) -> WorkflowAnalysisResult:
        workflow_type = _classify_workflow(message)
        if workflow_type != WorkflowType.PROCUREMENT_REQUEST:
            raise ValueError("Only procurement workflow analysis is supported in Phase 4")

        draft = extract_procurement_request(message=message, requested_by="Alice Zhang")
        rag_answer = RagService().query_policy(f"{message} 采购 预算 IT设备 审批 金额")
        compliance_results = evaluate_procurement_compliance(draft)
        approval_chain = plan_procurement_approval_chain(draft, compliance_results)
        proposed_actions = register_proposed_actions(
            session_id=session_id,
            actions=[
                build_create_procurement_action(
                    draft=draft,
                    approval_chain=approval_chain,
                    compliance_results=compliance_results,
                )
            ],
        )
        trace = [
            {"step": "classify_intent", "status": "success", "workflow_type": workflow_type},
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
        ]
        audit_events = [build_trace_event(session_id, trace)]

        return WorkflowAnalysisResult(
            workflow_id=f"{session_id}-procurement",
            workflow_type=workflow_type,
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


def _classify_workflow(message: str) -> WorkflowType:
    procurement_keywords = ["采购", "购买", "预算", "供应商", "报价", "设备", "MacBook"]
    if any(keyword in message for keyword in procurement_keywords):
        return WorkflowType.PROCUREMENT_REQUEST
    return WorkflowType.REIMBURSEMENT_REQUEST
