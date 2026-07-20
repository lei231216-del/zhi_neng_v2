import re

from sqlmodel import Session

from app.core.database import create_db_and_tables, engine
from app.domain.procurement import (
    ApprovalStep,
    ComplianceCheckResult,
    ProcurementRequest,
    ProcurementRequestDraft,
)
from app.repositories.users import ensure_demo_user_exists, get_demo_user_by_id
from app.services.procurement_compliance import (
    evaluate_procurement_compliance,
    plan_procurement_approval_chain,
)

CORE_CONFIRMATION_FIELDS = [
    "item_name",
    "quantity",
    "estimated_amount",
    "department",
    "business_purpose",
]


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

    missing_core_fields = [
        field_name
        for field_name in CORE_CONFIRMATION_FIELDS
        if not _has_confirmation_field_value(field_name, draft.get(field_name))
    ]
    if missing_core_fields:
        raise ValueError(
            "Procurement request requires complete core fields before confirmation: "
            + ", ".join(missing_core_fields)
        )

    if not _has_non_empty_string(draft.get("vendor")) or not _has_non_empty_string(
        draft.get("quote")
    ):
        raise ValueError("Procurement request requires vendor and quote before confirmation")

    action_id = payload.get("action_id")
    request_id = _build_request_id(draft, action_id)
    requester_user_id, requested_by, department_id = _resolve_trusted_requester_context(payload)
    draft_model = ProcurementRequestDraft.model_validate(draft)
    compliance_check_results = evaluate_procurement_compliance(
        draft_model,
        requester_user_id=requester_user_id,
        department_id=department_id,
    )
    expected_approval_chain = plan_procurement_approval_chain(
        draft_model,
        compliance_check_results,
        requester_user_id=requester_user_id,
        department_id=department_id,
    )
    approval_chain = _validate_approval_chain(
        payload.get("approval_chain", []),
        requester_user_id=requester_user_id,
        expected_approval_chain=expected_approval_chain,
    )
    compliance_results = [
        compliance_result.model_dump() for compliance_result in compliance_check_results
    ]
    request = _create_procurement_request(
        request_id=request_id,
        draft=draft,
        requester_user_id=requester_user_id,
        requested_by=requested_by,
        department_id=department_id,
        approval_chain=approval_chain,
        compliance_results=compliance_results,
    )

    return {
        "request_type": "procurement",
        "status": "submitted_for_approval",
        "id": request.id,
        "request_id": request.request_id,
        "item_name": draft.get("item_name"),
        "estimated_amount": draft.get("estimated_amount"),
        "requester_user_id": requester_user_id,
        "requested_by": request.requested_by,
        "department_id": department_id,
        "approval_chain": approval_chain,
    }


def _create_procurement_request(
    *,
    request_id: str,
    draft: dict[str, object],
    requester_user_id: int,
    requested_by: str,
    department_id: int | None,
    approval_chain: list[dict[str, object]],
    compliance_results: list[dict[str, object]],
) -> ProcurementRequest:
    create_db_and_tables()
    ensure_demo_user_exists(requester_user_id)
    approver_ids = [
        int(step["approver_id"]) for step in approval_chain if step.get("approver_id") is not None
    ]
    for approver_id in approver_ids:
        ensure_demo_user_exists(approver_id)

    with Session(engine) as session:
        request = ProcurementRequest(
            request_id=request_id,
            requester_user_id=requester_user_id,
            requested_by=requested_by,
            department_id=department_id,
            item_name=str(draft["item_name"]),
            quantity=int(draft["quantity"]),
            estimated_amount=int(draft["estimated_amount"]),
            department=str(draft["department"]),
            business_purpose=str(draft["business_purpose"]),
            vendor=str(draft["vendor"]),
            quote=str(draft["quote"]),
            approval_chain=approval_chain,
            compliance_results=compliance_results,
        )
        session.add(request)
        session.commit()
        session.refresh(request)
        return request


def _validate_approval_chain(
    approval_chain: object,
    requester_user_id: int,
    expected_approval_chain: list[ApprovalStep],
) -> list[dict[str, object]]:
    steps = _as_dict_list(approval_chain)
    if not steps:
        raise ValueError("Procurement request requires an approval chain before confirmation")

    expected_by_role = {str(step.role): step for step in expected_approval_chain}
    expected_roles = list(expected_by_role.keys())
    validated_steps = []
    for raw_step in steps:
        role = raw_step.get("role")
        approver_id = _coerce_positive_int(raw_step.get("approver_id"))
        approver_name = raw_step.get("approver_name")

        if not _has_non_empty_string(role):
            raise ValueError("Procurement request approval chain requires valid roles")
        normalized_role = str(role).strip()
        if approver_id is None or not _has_non_empty_string(approver_name):
            raise ValueError("Procurement request approval chain requires a concrete approver")
        if approver_id == requester_user_id:
            raise ValueError(
                "Procurement request requires an independent approver before confirmation"
            )

        validated_steps.append(
            {
                "role": normalized_role,
                "approver_id": approver_id,
                "approver_name": str(approver_name).strip(),
            }
        )

    actual_roles = [str(step["role"]) for step in validated_steps]
    duplicate_roles = [role for role in expected_roles if actual_roles.count(role) > 1]
    if duplicate_roles:
        raise ValueError(
            "Procurement request requires unique approval roles before confirmation; "
            "duplicate approval roles: " + ", ".join(duplicate_roles)
        )
    if actual_roles != expected_roles:
        missing_roles = [role for role in expected_roles if role not in actual_roles]
        unexpected_roles = [role for role in actual_roles if role not in expected_by_role]
        if missing_roles or unexpected_roles:
            problem_roles = missing_roles + unexpected_roles
            raise ValueError(
                "Procurement request requires required approval roles before confirmation: "
                + ", ".join(problem_roles)
            )
        raise ValueError(
            "Procurement request requires approval roles match expected order before confirmation"
        )

    actual_by_role = {str(step["role"]): step for step in validated_steps}
    canonical_steps = []
    for role, expected_step in expected_by_role.items():
        actual_step = actual_by_role[role]
        if (
            expected_step.approver_id is None
            or expected_step.approver_name is None
            or actual_step["approver_id"] != expected_step.approver_id
            or actual_step["approver_name"] != expected_step.approver_name
        ):
            raise ValueError(
                "Procurement request requires a trusted approver before confirmation: " + role
            )

        canonical_steps.append(
            {
                "role": role,
                "reason": expected_step.reason,
                "approver_id": expected_step.approver_id,
                "approver_name": expected_step.approver_name,
            }
        )

    return canonical_steps


def _resolve_trusted_requester_context(payload: dict[str, object]) -> tuple[int, str, int | None]:
    requester_user_id = _coerce_positive_int(payload.get("created_by"))
    if requester_user_id is None:
        raise ValueError("Procurement action requires a trusted requester before confirmation")

    requester = get_demo_user_by_id(requester_user_id)
    if requester is None:
        return requester_user_id, f"User {requester_user_id}", None

    department_id = requester.get("department_id")
    return (
        requester_user_id,
        str(requester["display_name"]),
        int(department_id) if department_id is not None else None,
    )


def _as_dict_list(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        raise ValueError("Procurement request approval chain must be a list")
    if not all(isinstance(item, dict) for item in value):
        raise ValueError("Procurement request approval chain must contain objects")
    return [dict(item) for item in value]


def _has_non_empty_string(value: object) -> bool:
    if not isinstance(value, str):
        return False
    return bool(value.strip())


def _has_confirmation_field_value(field_name: str, value: object) -> bool:
    if field_name in {"quantity", "estimated_amount"}:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0
    return _has_non_empty_string(value)


def _coerce_positive_int(value: object) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _build_request_id(draft: dict[str, object], action_id: object) -> str:
    item_name = str(draft.get("item_name") or "request").strip().lower()
    normalized_item = re.sub(r"[^a-z0-9]+", "-", item_name).strip("-") or "request"
    amount = draft.get("estimated_amount") or 0
    action_suffix = _normalize_request_part(action_id) or "request"
    return f"proc-{normalized_item}-{amount}-{action_suffix}"


def _normalize_request_part(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value).strip().lower()).strip("-")
