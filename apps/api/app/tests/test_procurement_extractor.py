from app.services.procurement_extractor import extract_procurement_request


def test_extracts_flagship_procurement_request():
    draft = extract_procurement_request(
        message="我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        requested_by="Alice Zhang",
    )

    assert draft.item_name == "MacBook Pro"
    assert draft.quantity == 3
    assert draft.estimated_amount == 60000
    assert draft.department == "算法组"
    assert draft.business_purpose == "给算法组新同事使用"
    assert draft.requested_by == "Alice Zhang"
    assert draft.vendor is None
    assert "vendor" in draft.missing_fields
    assert "quote" in draft.missing_fields


def test_marks_core_fields_missing_when_message_is_too_sparse():
    draft = extract_procurement_request(
        message="帮我走一下采购流程",
        requested_by="Alice Zhang",
    )

    assert draft.item_name is None
    assert draft.quantity is None
    assert draft.estimated_amount is None
    assert draft.department is None
    assert "item_name" in draft.missing_fields
    assert "quantity" in draft.missing_fields
    assert "estimated_amount" in draft.missing_fields
    assert "department" in draft.missing_fields
    assert "business_purpose" in draft.missing_fields


def test_extracts_generic_quantity_unit_item_name():
    draft = extract_procurement_request(
        message="我想采购 3 台显示器，预算 2 万，给设计组使用",
        requested_by="Alice Zhang",
    )

    assert draft.item_name == "显示器"
    assert draft.quantity == 3
    assert draft.estimated_amount == 20000
    assert draft.department == "设计组"
    assert draft.business_purpose == "给设计组使用"


def test_quote_amount_does_not_become_estimated_amount_without_budget_language():
    draft = extract_procurement_request(
        message="供应商 Apple Store 报价 6 万",
        requested_by="Alice Zhang",
    )

    assert draft.vendor == "Apple Store"
    assert draft.quote == "6 万"
    assert draft.estimated_amount is None
    assert "estimated_amount" in draft.missing_fields


def test_quote_amount_wording_does_not_become_estimated_amount():
    draft = extract_procurement_request(
        message="供应商 Apple Store 报价金额 6 万",
        requested_by="Alice",
    )

    assert draft.vendor == "Apple Store"
    assert draft.quote == "6 万"
    assert draft.estimated_amount is None
    assert "estimated_amount" in draft.missing_fields


def test_extracts_vendor_and_concrete_quote_without_punctuation_delimiter():
    draft = extract_procurement_request(
        message="供应商 Apple Store 报价 60000",
        requested_by="Alice Zhang",
    )

    assert draft.vendor == "Apple Store"
    assert draft.quote == "60000"
    assert "vendor" not in draft.missing_fields
    assert "quote" not in draft.missing_fields


def test_does_not_mark_quote_provided_when_quote_is_not_yet_available():
    draft = extract_procurement_request(
        message="供应商 Apple Store，报价还没拿到",
        requested_by="Alice Zhang",
    )

    assert draft.vendor == "Apple Store"
    assert draft.quote is None
    assert "vendor" not in draft.missing_fields
    assert "quote" in draft.missing_fields
