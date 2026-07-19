import json
import os
from pathlib import Path
from urllib.parse import quote

import httpx


API_BASE_URL = os.getenv("OFFICE_AGENT_BASE_URL", "http://127.0.0.1:8001")
API_URL = os.getenv("OFFICE_AGENT_API_URL", f"{API_BASE_URL}/agent/message")


def load_cases() -> list[dict]:
    path = Path(__file__).parent / "cases" / "office_agent_cases.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def evaluate_case(case: dict) -> dict:
    setup_case(case)
    response = httpx.post(
        _case_url(case),
        json={"session_id": case["id"], "user_id": 1, "message": case["input"]},
        timeout=30,
        trust_env=False,
    )
    response.raise_for_status()
    body = response.json()
    action_types = [action["action_type"] for action in body.get("proposed_actions", [])]
    citations = body.get("rag_answer", {}).get("citations", [])
    has_citation = bool(citations)
    expected_document = case.get("expected_document")
    document_ok = expected_document is None or (
        bool(citations) and citations[0].get("document_name") == expected_document
    )
    lifecycle_result = evaluate_action_lifecycle(case, body)
    workflow_result = evaluate_workflow_expectations(case, body)

    return {
        "id": case["id"],
        "citation_ok": has_citation == case["expected_citation"],
        "actions_ok": sorted(action_types) == sorted(case["expected_actions"]),
        "document_ok": document_ok,
        "lifecycle_ok": lifecycle_result["ok"],
        "lifecycle_status": lifecycle_result["status"],
        "workflow_ok": workflow_result["ok"],
        "workflow_type": workflow_result["workflow_type"],
        "actual_actions": action_types,
    }


def setup_case(case: dict) -> None:
    setup_document = case.get("setup_document")
    if setup_document is None:
        return

    response = httpx.post(
        f"{_derive_api_base_url()}/knowledge/documents",
        json=setup_document,
        timeout=30,
        trust_env=False,
    )
    response.raise_for_status()


def evaluate_action_lifecycle(case: dict, body: dict) -> dict:
    expected_status = case.get("expected_confirm_status")
    if expected_status is None:
        return {"ok": True, "status": None}

    actions = body.get("proposed_actions", [])
    if not actions:
        return {"ok": False, "status": "missing_action"}

    action_id = actions[0]["action_id"]
    response = httpx.post(
        f"{_derive_api_base_url()}/agent/actions/{quote(action_id, safe='')}/confirm",
        timeout=30,
        trust_env=False,
    )
    response.raise_for_status()
    action = response.json()
    execution_result = action.get("execution_result")
    audit_event = action.get("audit_event") or {}

    return {
        "ok": (
            action.get("status") == expected_status
            and bool(execution_result)
            and audit_event.get("event_type") == "action_executed"
        ),
        "status": action.get("status"),
    }


def evaluate_workflow_expectations(case: dict, body: dict) -> dict:
    expected_workflow_type = case.get("expected_workflow_type")
    if expected_workflow_type is None:
        return {"ok": True, "workflow_type": None}

    workflow_type_ok = body.get("workflow_type") == expected_workflow_type
    expected_roles = case.get("expected_approval_roles", [])
    actual_roles = [step.get("role") for step in body.get("approval_chain", [])]
    expected_rules = case.get("expected_compliance_rule_ids", [])
    actual_rules = [result.get("rule_id") for result in body.get("compliance_results", [])]

    return {
        "ok": (
            workflow_type_ok
            and all(role in actual_roles for role in expected_roles)
            and all(rule_id in actual_rules for rule_id in expected_rules)
        ),
        "workflow_type": body.get("workflow_type"),
    }


def _case_url(case: dict) -> str:
    api_path = case.get("api_path")
    if api_path:
        return f"{_derive_api_base_url()}{api_path}"
    return API_URL


def _derive_api_base_url() -> str:
    if os.getenv("OFFICE_AGENT_BASE_URL"):
        return API_BASE_URL
    if API_URL.endswith("/agent/message"):
        return API_URL.removesuffix("/agent/message")
    return API_BASE_URL


def main() -> None:
    results = [evaluate_case(case) for case in load_cases()]
    passed = sum(
        1
        for result in results
        if result["citation_ok"]
        and result["actions_ok"]
        and result["document_ok"]
        and result["lifecycle_ok"]
        and result["workflow_ok"]
    )
    print(
        json.dumps(
            {"passed": passed, "total": len(results), "results": results},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
