from app.domain.procurement import (
    ApprovalRole,
    ApprovalStep,
    ComplianceCheckResult,
    ComplianceSeverity,
    ProcurementRequestDraft,
)
from app.repositories.users import resolve_demo_approver_for_role


IT_EQUIPMENT_TERMS = ["MacBook", "电脑", "笔记本", "服务器", "显示器"]


def evaluate_procurement_compliance(
    draft: ProcurementRequestDraft,
    requester_user_id: int | None = None,
    department_id: int | None = None,
) -> list[ComplianceCheckResult]:
    return [
        _amount_threshold_rule(draft),
        _it_equipment_review_rule(draft),
        _missing_materials_rule(draft),
        _self_approval_rule(
            requester_user_id=requester_user_id,
            department_id=department_id,
        ),
    ]


def plan_procurement_approval_chain(
    draft: ProcurementRequestDraft,
    compliance_results: list[ComplianceCheckResult],
    requester_user_id: int | None = None,
    department_id: int | None = None,
) -> list[ApprovalStep]:
    _ = draft
    roles = {ApprovalRole.DEPARTMENT_MANAGER}

    for result in compliance_results:
        if result.rule_id == "procurement.amount_threshold":
            if _indicates_finance_review(result):
                roles.add(ApprovalRole.FINANCE_REVIEWER)
            if _indicates_general_manager_review(result):
                roles.add(ApprovalRole.FINANCE_REVIEWER)
                roles.add(ApprovalRole.PROCUREMENT_REVIEWER)
                roles.add(ApprovalRole.GENERAL_MANAGER)

        if (
            result.rule_id == "procurement.it_equipment_review"
            and result.severity == ComplianceSeverity.WARNING
        ):
            roles.add(ApprovalRole.PROCUREMENT_REVIEWER)

    reasons = {
        ApprovalRole.DEPARTMENT_MANAGER: "Business necessity and department budget",
        ApprovalRole.FINANCE_REVIEWER: "Amount reaches finance review threshold",
        ApprovalRole.PROCUREMENT_REVIEWER: "Procurement review is required by policy",
        ApprovalRole.GENERAL_MANAGER: "Amount exceeds 50000",
    }
    role_order = [
        ApprovalRole.DEPARTMENT_MANAGER,
        ApprovalRole.FINANCE_REVIEWER,
        ApprovalRole.PROCUREMENT_REVIEWER,
        ApprovalRole.GENERAL_MANAGER,
    ]
    return [
        _build_approval_step(
            role=role,
            reason=reasons[role],
            requester_user_id=requester_user_id,
            department_id=department_id,
        )
        for role in role_order
        if role in roles
    ]


def _build_approval_step(
    role: ApprovalRole,
    reason: str,
    requester_user_id: int | None,
    department_id: int | None,
) -> ApprovalStep:
    if requester_user_id is None:
        return ApprovalStep(role=role, reason=reason)

    approver = resolve_demo_approver_for_role(
        role=str(role),
        requester_user_id=requester_user_id,
        department_id=department_id,
    )
    return ApprovalStep(
        role=role,
        reason=reason,
        approver_id=int(approver["id"]) if approver is not None else None,
        approver_name=str(approver["display_name"]) if approver is not None else None,
    )


def _amount_threshold_rule(draft: ProcurementRequestDraft) -> ComplianceCheckResult:
    if draft.estimated_amount is None:
        return ComplianceCheckResult(
            rule_id="procurement.amount_threshold",
            severity=ComplianceSeverity.WARNING,
            message="采购金额缺失，无法判断审批阈值。",
            evidence=["采购金额决定审批链。"],
            required_fields=["estimated_amount"],
            suggested_next_step="补充预计采购金额。",
        )

    if draft.estimated_amount > 50000:
        return ComplianceCheckResult(
            rule_id="procurement.amount_threshold",
            severity=ComplianceSeverity.WARNING,
            message="采购金额超过 50000 元，需要总经理审批。",
            evidence=["采购金额超过 50000 元时，需要部门负责人、财务、采购和总经理审批。"],
            required_fields=[],
            suggested_next_step="生成包含总经理审批的审批链。",
        )

    if draft.estimated_amount >= 10000:
        return ComplianceCheckResult(
            rule_id="procurement.amount_threshold",
            severity=ComplianceSeverity.WARNING,
            message="采购金额达到 10000 元，需要财务审批。",
            evidence=["采购金额 10000 元至 50000 元需要部门负责人和财务审批。"],
            required_fields=[],
            suggested_next_step="生成包含财务审批的审批链。",
        )

    return ComplianceCheckResult(
        rule_id="procurement.amount_threshold",
        severity=ComplianceSeverity.PASS,
        message="采购金额低于 10000 元，部门负责人审批即可。",
        evidence=["采购金额低于 10000 元时，由部门负责人审批。"],
        required_fields=[],
        suggested_next_step="生成部门负责人审批节点。",
    )


def _it_equipment_review_rule(draft: ProcurementRequestDraft) -> ComplianceCheckResult:
    if _is_it_equipment(draft.item_name):
        return ComplianceCheckResult(
            rule_id="procurement.it_equipment_review",
            severity=ComplianceSeverity.WARNING,
            message="IT 设备采购需要采购复核和资产登记。",
            evidence=["笔记本电脑等 IT 设备采购需要采购专员复核，并在到货后完成资产登记。"],
            required_fields=[],
            suggested_next_step="加入采购复核节点。",
        )

    return ComplianceCheckResult(
        rule_id="procurement.it_equipment_review",
        severity=ComplianceSeverity.PASS,
        message="未识别为 IT 设备采购。",
        evidence=[],
        required_fields=[],
        suggested_next_step="按普通采购流程处理。",
    )


def _missing_materials_rule(draft: ProcurementRequestDraft) -> ComplianceCheckResult:
    material_fields = []
    if not draft.vendor:
        material_fields.append("vendor")
    if not draft.quote:
        material_fields.append("quote")

    if material_fields:
        return ComplianceCheckResult(
            rule_id="procurement.missing_materials",
            severity=ComplianceSeverity.WARNING,
            message="供应商或报价材料缺失，确认采购前需要补充。",
            evidence=["采购申请确认前需要供应商和报价材料。"],
            required_fields=material_fields,
            suggested_next_step="先向申请人收集供应商和报价信息。",
        )

    return ComplianceCheckResult(
        rule_id="procurement.missing_materials",
        severity=ComplianceSeverity.PASS,
        message="供应商和报价材料已提供。",
        evidence=[],
        required_fields=[],
        suggested_next_step="可以提交采购申请。",
    )


def _self_approval_rule(
    requester_user_id: int | None,
    department_id: int | None,
) -> ComplianceCheckResult:
    if requester_user_id is not None:
        approver = resolve_demo_approver_for_role(
            role=str(ApprovalRole.DEPARTMENT_MANAGER),
            requester_user_id=requester_user_id,
            department_id=department_id,
        )
        if approver is not None and int(approver["id"]) != requester_user_id:
            return ComplianceCheckResult(
                rule_id="procurement.self_approval_block",
                severity=ComplianceSeverity.PASS,
                message=f"已解析独立审批人 {approver['display_name']}，申请人不会作为唯一审批人。",
                evidence=["采购申请必须经过独立审批人。"],
                required_fields=[],
                suggested_next_step="保留独立审批人校验记录。",
            )

        return ComplianceCheckResult(
            rule_id="procurement.self_approval_block",
            severity=ComplianceSeverity.BLOCK,
            message="未解析到独立审批人，不能确认采购申请。",
            evidence=["采购申请必须经过独立审批人。"],
            required_fields=["approver_id"],
            suggested_next_step="补充独立审批人后再提交。",
        )

    return ComplianceCheckResult(
        rule_id="procurement.self_approval_block",
        severity=ComplianceSeverity.WARNING,
        message="审批人身份尚未解析，确认前需要校验独立审批人。",
        evidence=["采购申请必须经过独立审批人。"],
        required_fields=[],
        suggested_next_step="由审批人解析或人工复核确认申请人不是唯一审批人。",
    )


def _is_it_equipment(item_name: str | None) -> bool:
    if item_name is None:
        return False
    normalized_item_name = item_name.lower()
    return any(term.lower() in normalized_item_name for term in IT_EQUIPMENT_TERMS)


def _indicates_finance_review(result: ComplianceCheckResult) -> bool:
    if result.severity != ComplianceSeverity.WARNING:
        return False
    text = _result_text(result)
    return "财务" in text or "10000" in text


def _indicates_general_manager_review(result: ComplianceCheckResult) -> bool:
    if result.severity != ComplianceSeverity.WARNING:
        return False
    text = _result_text(result)
    return "总经理" in text or "超过 50000" in text or ">50000" in text


def _result_text(result: ComplianceCheckResult) -> str:
    return " ".join(
        [
            result.message,
            result.suggested_next_step,
            *result.evidence,
        ]
    )
