import re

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


def build_procurement_request_result(payload: dict[str, object]) -> dict[str, object]:
    draft = payload.get("draft")
    if not isinstance(draft, dict):
        raise ValueError("Procurement action payload must include draft")

    if not _has_non_empty_value(draft.get("vendor")) or not _has_non_empty_value(
        draft.get("quote")
    ):
        raise ValueError("Procurement request requires vendor and quote before confirmation")

    return {
        "request_type": "procurement",
        "status": "submitted_for_approval",
        "request_id": _build_request_id(draft),
        "item_name": draft.get("item_name"),
        "estimated_amount": draft.get("estimated_amount"),
        "requester_user_id": payload.get("requester_user_id"),
        "requested_by": payload.get("requested_by") or draft.get("requested_by"),
        "department_id": payload.get("department_id"),
        "approval_chain": payload.get("approval_chain", []),
    }


def _has_non_empty_value(value: object) -> bool:
    if value is None:
        return False
    return bool(str(value).strip())


def _build_request_id(draft: dict[str, object]) -> str:
    item_name = str(draft.get("item_name") or "request").strip().lower()
    normalized_item = re.sub(r"[^a-z0-9]+", "-", item_name).strip("-") or "request"
    amount = draft.get("estimated_amount") or 0
    return f"proc-{normalized_item}-{amount}"
