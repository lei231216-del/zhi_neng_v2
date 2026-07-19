import re

from app.domain.procurement import ProcurementRequestDraft


CORE_REQUIRED_FIELDS = [
    "item_name",
    "quantity",
    "estimated_amount",
    "department",
    "business_purpose",
]
MATERIAL_REQUIRED_FIELDS = ["vendor", "quote"]


def extract_procurement_request(message: str, requested_by: str) -> ProcurementRequestDraft:
    draft = ProcurementRequestDraft(
        item_name=_extract_item_name(message),
        quantity=_extract_quantity(message),
        estimated_amount=_extract_amount(message),
        department=_extract_department(message),
        business_purpose=_extract_business_purpose(message),
        vendor=_extract_vendor(message),
        quote=_extract_quote(message),
        requested_by=requested_by,
    )
    draft.missing_fields = _missing_fields(draft)
    return draft


def _extract_item_name(message: str) -> str | None:
    if "MacBook Pro" in message:
        return "MacBook Pro"
    if "MacBook" in message:
        return "MacBook"
    if "电脑" in message or "笔记本" in message:
        return "笔记本电脑"

    match = re.search(
        r"采购\s*(?:\d+\s*[台个件]\s*)?(.+?)(?:\s*(?:预算|金额|报价|quote)|[，。,.]|$)",
        message,
        re.IGNORECASE,
    )
    if match:
        item_name = match.group(1).strip("，。,. ")
        if item_name in {"流程"}:
            return None
        return item_name or None
    return None


def _extract_quantity(message: str) -> int | None:
    match = re.search(r"(\d+)\s*[台个件]", message)
    if match:
        return int(match.group(1))
    return None


def _extract_amount(message: str) -> int | None:
    for wan_match in re.finditer(r"(?:预算|金额)\s*(\d+(?:\.\d+)?)\s*万", message):
        if _is_quote_amount_match(message, wan_match.start()):
            continue
        return int(float(wan_match.group(1)) * 10000)

    for yuan_match in re.finditer(r"(?:预算|金额)\s*(\d{4,})", message):
        if _is_quote_amount_match(message, yuan_match.start()):
            continue
        return int(yuan_match.group(1))
    return None


def _is_quote_amount_match(message: str, match_start: int) -> bool:
    prefix = message[:match_start].rstrip()
    return prefix.endswith("报价") or prefix.lower().endswith("quote")


def _extract_department(message: str) -> str | None:
    match = re.search(r"给(.+?)(?:新同事|团队|部门|使用|用)", message)
    if match:
        department = match.group(1).strip()
        return department or None
    return None


def _extract_business_purpose(message: str) -> str | None:
    match = re.search(r"(给.+?(?:使用|用))", message)
    if match:
        return match.group(1).strip("，。,. ")
    return None


def _extract_vendor(message: str) -> str | None:
    match = re.search(
        r"供应商[:：]?\s*(.+?)(?:\s*(?:报价|quote|预算|金额)|[，。,.]|$)",
        message,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).strip("，。,. ")
    return None


def _extract_quote(message: str) -> str | None:
    match = re.search(r"(?:报价|quote)[:：]?\s*([^，。,.]+)", message, re.IGNORECASE)
    if not match:
        return None

    quote = match.group(1).strip()
    quote = re.sub(r"^(?:金额|amount)\s*", "", quote, flags=re.IGNORECASE)
    if not quote or quote.startswith(("还没", "没", "未", "暂无", "待")):
        return None
    if "没拿到" in quote or "未提供" in quote:
        return None
    return quote


def _missing_fields(draft: ProcurementRequestDraft) -> list[str]:
    missing = []
    for field_name in CORE_REQUIRED_FIELDS + MATERIAL_REQUIRED_FIELDS:
        if getattr(draft, field_name) in (None, ""):
            missing.append(field_name)
    return missing
