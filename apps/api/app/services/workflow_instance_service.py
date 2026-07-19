from app.domain.agent import AgentAction, AgentActionStatus
from app.domain.procurement import WorkflowAnalysisResult
from app.domain.workflows import WorkflowInstance, WorkflowInstanceStatus
from app.repositories.actions import get_action_by_action_id
from app.repositories.workflows import (
    create_workflow_instance,
    get_workflow_by_workflow_id,
    list_workflow_instances,
    update_workflows_for_action_id,
)


def persist_workflow_analysis(result: WorkflowAnalysisResult) -> WorkflowInstance:
    action_ids = [str(action["action_id"]) for action in result.proposed_actions]
    return create_workflow_instance(
        {
            "workflow_id": result.workflow_id,
            "session_id": result.session_id,
            "user_id": result.user_id,
            "workflow_type": str(result.workflow_type),
            "status": WorkflowInstanceStatus.AWAITING_CONFIRMATION,
            "title": _build_title(result),
            "summary": _build_summary(result),
            "draft": result.draft.model_dump(),
            "rag_answer": result.rag_answer,
            "citations": [citation.model_dump() for citation in result.citations],
            "compliance_results": [
                compliance_result.model_dump()
                for compliance_result in result.compliance_results
            ],
            "approval_chain": [step.model_dump() for step in result.approval_chain],
            "proposed_action_ids": action_ids,
            "trace": result.trace,
        }
    )


def list_workflows() -> list[dict[str, object]]:
    return [_workflow_to_response(instance) for instance in list_workflow_instances()]


def get_workflow(workflow_id: str) -> dict[str, object] | None:
    instance = get_workflow_by_workflow_id(workflow_id)
    if instance is None:
        return None
    return _workflow_to_response(instance)


def sync_workflows_for_action_status(
    action_id: str,
    action_status: AgentActionStatus,
) -> None:
    workflow_status_by_action_status = {
        AgentActionStatus.EXECUTED: WorkflowInstanceStatus.EXECUTED,
        AgentActionStatus.REJECTED: WorkflowInstanceStatus.REJECTED,
    }
    workflow_status = workflow_status_by_action_status.get(action_status)
    if workflow_status is None:
        return
    update_workflows_for_action_id(action_id=action_id, status=workflow_status)


def mark_workflows_for_action_blocked(action_id: str) -> None:
    update_workflows_for_action_id(
        action_id=action_id,
        status=WorkflowInstanceStatus.BLOCKED,
    )


def _workflow_to_response(instance: WorkflowInstance) -> dict[str, object]:
    proposed_actions = [
        _action_to_response(action)
        for action in (
            get_action_by_action_id(action_id)
            for action_id in instance.proposed_action_ids
        )
        if action is not None
    ]
    return {
        "workflow_id": instance.workflow_id,
        "session_id": instance.session_id,
        "user_id": instance.user_id,
        "workflow_type": instance.workflow_type,
        "status": instance.status,
        "title": instance.title,
        "summary": instance.summary,
        "draft": instance.draft,
        "rag_answer": instance.rag_answer,
        "citations": instance.citations,
        "compliance_results": instance.compliance_results,
        "approval_chain": instance.approval_chain,
        "proposed_action_ids": instance.proposed_action_ids,
        "proposed_actions": proposed_actions,
        "trace": instance.trace,
        "created_at": instance.created_at.isoformat(),
        "updated_at": instance.updated_at.isoformat(),
    }


def _build_title(result: WorkflowAnalysisResult) -> str:
    item_name = result.draft.item_name or "未命名采购"
    return f"采购申请：{item_name}"


def _build_summary(result: WorkflowAnalysisResult) -> str:
    item_name = result.draft.item_name or "未命名采购"
    amount = result.draft.estimated_amount or 0
    return f"采购申请：{item_name} / {amount} 元"


def _action_to_response(action: AgentAction) -> dict[str, object]:
    return {
        "action_id": action.action_id,
        "session_id": action.session_id,
        "action_type": action.action_type,
        "summary": action.summary,
        "payload": action.payload,
        "requires_confirmation": action.requires_confirmation,
        "status": action.status,
        "execution_result": action.execution_result,
        "audit_event": None,
        "created_by": action.created_by,
    }
