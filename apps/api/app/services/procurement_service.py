from app.domain.procurement import (
    ApprovalStep,
    ComplianceCheckResult,
    ProcurementRequestDraft,
)


def build_create_procurement_action(
    draft: ProcurementRequestDraft,
    approval_chain: list[ApprovalStep],
    compliance_results: list[ComplianceCheckResult],
    requester_user_id: int,
    requested_by: str,
    department_id: int | None,
) -> dict[str, object]:
    item_name = draft.item_name or "未命名采购"
    amount = draft.estimated_amount or 0
    return {
        "action_type": "create_procurement_request",
        "summary": f"创建采购申请：{item_name}，预计金额 {amount} 元",
        "payload": {
            "requester_user_id": requester_user_id,
            "requested_by": requested_by,
            "department_id": department_id,
            "draft": draft.model_dump(),
            "approval_chain": [step.model_dump() for step in approval_chain],
            "compliance_results": [result.model_dump() for result in compliance_results],
        },
        "requires_confirmation": True,
    }
