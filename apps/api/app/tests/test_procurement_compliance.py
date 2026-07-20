import pytest

from app.domain.procurement import (
    ApprovalRole,
    ComplianceCheckResult,
    ComplianceSeverity,
    ProcurementRequestDraft,
)
from app.services.procurement_compliance import (
    evaluate_procurement_compliance,
    plan_procurement_approval_chain,
)


def test_high_amount_it_purchase_requires_finance_procurement_and_general_manager():
    draft = ProcurementRequestDraft(
        item_name="MacBook Pro",
        quantity=3,
        estimated_amount=60000,
        department="算法组",
        business_purpose="给算法组新同事使用",
        requested_by="Alice Zhang",
        missing_fields=["vendor", "quote"],
    )

    results = evaluate_procurement_compliance(draft)
    rule_ids = {result.rule_id for result in results}
    chain = plan_procurement_approval_chain(draft, results)
    roles = [step.role for step in chain]

    assert "procurement.amount_threshold" in rule_ids
    assert "procurement.it_equipment_review" in rule_ids
    assert "procurement.missing_materials" in rule_ids
    assert any(
        result.rule_id == "procurement.amount_threshold"
        and result.severity == ComplianceSeverity.WARNING
        for result in results
    )
    assert roles == [
        ApprovalRole.DEPARTMENT_MANAGER,
        ApprovalRole.FINANCE_REVIEWER,
        ApprovalRole.PROCUREMENT_REVIEWER,
        ApprovalRole.GENERAL_MANAGER,
    ]


def test_low_amount_non_it_purchase_only_requires_department_manager():
    draft = ProcurementRequestDraft(
        item_name="白板笔",
        quantity=20,
        estimated_amount=800,
        department="运营组",
        business_purpose="会议室补充办公用品",
        vendor="办公用品供应商",
        quote="provided",
        requested_by="Alice Zhang",
        missing_fields=[],
    )

    results = evaluate_procurement_compliance(draft)
    chain = plan_procurement_approval_chain(draft, results)

    assert [step.role for step in chain] == [ApprovalRole.DEPARTMENT_MANAGER]
    assert all(result.severity != ComplianceSeverity.BLOCK for result in results)


@pytest.mark.parametrize(
    ("amount", "expected_amount_severity", "expected_roles"),
    [
        (9999, ComplianceSeverity.PASS, [ApprovalRole.DEPARTMENT_MANAGER]),
        (
            10000,
            ComplianceSeverity.WARNING,
            [ApprovalRole.DEPARTMENT_MANAGER, ApprovalRole.FINANCE_REVIEWER],
        ),
        (
            50000,
            ComplianceSeverity.WARNING,
            [ApprovalRole.DEPARTMENT_MANAGER, ApprovalRole.FINANCE_REVIEWER],
        ),
        (
            50001,
            ComplianceSeverity.WARNING,
            [
                ApprovalRole.DEPARTMENT_MANAGER,
                ApprovalRole.FINANCE_REVIEWER,
                ApprovalRole.PROCUREMENT_REVIEWER,
                ApprovalRole.GENERAL_MANAGER,
            ],
        ),
    ],
)
def test_amount_threshold_boundaries(amount, expected_amount_severity, expected_roles):
    draft = ProcurementRequestDraft(
        item_name="白板笔",
        quantity=20,
        estimated_amount=amount,
        department="运营组",
        business_purpose="会议室补充办公用品",
        vendor="办公用品供应商",
        quote="provided",
        requested_by="Alice Zhang",
        missing_fields=[],
    )

    results = evaluate_procurement_compliance(draft)
    amount_result = next(
        result for result in results if result.rule_id == "procurement.amount_threshold"
    )
    chain = plan_procurement_approval_chain(draft, results)

    assert amount_result.severity == expected_amount_severity
    assert [step.role for step in chain] == expected_roles


def test_missing_amount_warns_and_requests_estimated_amount():
    draft = ProcurementRequestDraft(
        item_name="白板笔",
        quantity=20,
        estimated_amount=None,
        department="运营组",
        business_purpose="会议室补充办公用品",
        vendor="办公用品供应商",
        quote="provided",
        requested_by="Alice Zhang",
        missing_fields=[],
    )

    results = evaluate_procurement_compliance(draft)
    amount_result = next(
        result for result in results if result.rule_id == "procurement.amount_threshold"
    )

    assert amount_result.severity == ComplianceSeverity.WARNING
    assert amount_result.required_fields == ["estimated_amount"]


def test_missing_materials_derive_from_actual_fields_when_metadata_is_stale():
    draft = ProcurementRequestDraft(
        item_name="白板笔",
        quantity=20,
        estimated_amount=800,
        department="运营组",
        business_purpose="会议室补充办公用品",
        vendor=None,
        quote=None,
        requested_by="Alice Zhang",
        missing_fields=[],
    )

    results = evaluate_procurement_compliance(draft)
    materials_result = next(
        result for result in results if result.rule_id == "procurement.missing_materials"
    )

    assert materials_result.severity == ComplianceSeverity.WARNING
    assert materials_result.required_fields == ["vendor", "quote"]


def test_missing_materials_ignore_stale_metadata_when_actual_fields_are_present():
    draft = ProcurementRequestDraft(
        item_name="白板笔",
        quantity=20,
        estimated_amount=800,
        department="运营组",
        business_purpose="会议室补充办公用品",
        vendor="办公用品供应商",
        quote="provided",
        requested_by="Alice Zhang",
        missing_fields=["vendor", "quote"],
    )

    results = evaluate_procurement_compliance(draft)
    materials_result = next(
        result for result in results if result.rule_id == "procurement.missing_materials"
    )

    assert materials_result.severity == ComplianceSeverity.PASS
    assert materials_result.required_fields == []


def test_self_approval_rule_requires_independent_approver_verification():
    draft = ProcurementRequestDraft(
        item_name="白板笔",
        quantity=20,
        estimated_amount=800,
        department="运营组",
        business_purpose="会议室补充办公用品",
        vendor="办公用品供应商",
        quote="provided",
        requested_by="Alice Zhang",
        missing_fields=[],
    )

    results = evaluate_procurement_compliance(draft)
    self_approval_result = next(
        result
        for result in results
        if result.rule_id == "procurement.self_approval_block"
    )

    assert self_approval_result.severity == ComplianceSeverity.WARNING
    assert "独立审批人" in self_approval_result.message
    assert "不会作为唯一审批人" not in self_approval_result.message


def test_self_approval_rule_passes_when_concrete_independent_approver_is_resolved():
    draft = ProcurementRequestDraft(
        item_name="白板笔",
        quantity=20,
        estimated_amount=800,
        department="运营组",
        business_purpose="会议室补充办公用品",
        vendor="办公用品供应商",
        quote="provided",
        requested_by="Alice Zhang",
        missing_fields=[],
    )

    results = evaluate_procurement_compliance(
        draft,
        requester_user_id=1,
        department_id=1,
    )
    self_approval_result = next(
        result
        for result in results
        if result.rule_id == "procurement.self_approval_block"
    )

    assert self_approval_result.severity == ComplianceSeverity.PASS
    assert "Frank Chen" in self_approval_result.message


def test_planner_derives_roles_from_compliance_results():
    draft = ProcurementRequestDraft(
        item_name="白板笔",
        quantity=20,
        estimated_amount=800,
        department="运营组",
        business_purpose="会议室补充办公用品",
        vendor="办公用品供应商",
        quote="provided",
        requested_by="Alice Zhang",
        missing_fields=[],
    )
    results = [
        ComplianceCheckResult(
            rule_id="procurement.amount_threshold",
            severity=ComplianceSeverity.WARNING,
            message="采购金额超过 50000 元，需要总经理审批。",
            evidence=["采购金额超过 50000 元时，需要部门负责人、财务、采购和总经理审批。"],
            required_fields=[],
            suggested_next_step="生成包含总经理审批的审批链。",
        ),
        ComplianceCheckResult(
            rule_id="procurement.it_equipment_review",
            severity=ComplianceSeverity.WARNING,
            message="IT 设备采购需要采购复核和资产登记。",
            evidence=[],
            required_fields=[],
            suggested_next_step="加入采购复核节点。",
        ),
    ]

    chain = plan_procurement_approval_chain(draft, results)

    assert [step.role for step in chain] == [
        ApprovalRole.DEPARTMENT_MANAGER,
        ApprovalRole.FINANCE_REVIEWER,
        ApprovalRole.PROCUREMENT_REVIEWER,
        ApprovalRole.GENERAL_MANAGER,
    ]


def test_english_it_equipment_matching_is_case_insensitive():
    draft = ProcurementRequestDraft(
        item_name="macbook pro",
        quantity=3,
        estimated_amount=800,
        department="算法组",
        business_purpose="给算法组新同事使用",
        vendor="Apple Store",
        quote="provided",
        requested_by="Alice Zhang",
        missing_fields=[],
    )

    results = evaluate_procurement_compliance(draft)
    it_result = next(
        result for result in results if result.rule_id == "procurement.it_equipment_review"
    )
    chain = plan_procurement_approval_chain(draft, results)

    assert it_result.severity == ComplianceSeverity.WARNING
    assert [step.role for step in chain] == [
        ApprovalRole.DEPARTMENT_MANAGER,
        ApprovalRole.PROCUREMENT_REVIEWER,
    ]
