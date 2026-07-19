from app.domain.procurement import ApprovalRole, ComplianceSeverity, ProcurementRequestDraft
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
