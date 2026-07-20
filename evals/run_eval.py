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
    action_types = [
        action["action_type"] for action in body.get("proposed_actions", [])
    ]
    citations = body.get("rag_answer", {}).get("citations", [])
    has_citation = bool(citations)
    expected_document = case.get("expected_document")
    document_ok = expected_document is None or (
        bool(citations) and citations[0].get("document_name") == expected_document
    )
    lifecycle_result = evaluate_action_lifecycle(case, body)
    workflow_result = evaluate_workflow_expectations(case, body)
    workflow_replay_result = evaluate_workflow_replay(case, body)

    return {
        "id": case["id"],
        "citation_ok": has_citation == case["expected_citation"],
        "actions_ok": sorted(action_types) == sorted(case["expected_actions"]),
        "document_ok": document_ok,
        "lifecycle_ok": lifecycle_result["ok"],
        "lifecycle_status": lifecycle_result["status"],
        "workflow_ok": workflow_result["ok"],
        "workflow_replay_ok": workflow_replay_result["ok"],
        "workflow_replay_status": workflow_replay_result["status"],
        "workflow_type": workflow_result["workflow_type"],
        "workflow_type_ok": workflow_result["workflow_type_ok"],
        "actual_approval_roles": workflow_result["actual_approval_roles"],
        "missing_approval_roles": workflow_result["missing_approval_roles"],
        "unexpected_approval_roles": workflow_result["unexpected_approval_roles"],
        "approval_role_order_ok": workflow_result["approval_role_order_ok"],
        "missing_approver_roles": workflow_result["missing_approver_roles"],
        "wrong_approver_roles": workflow_result["wrong_approver_roles"],
        "actual_compliance_rule_ids": workflow_result["actual_compliance_rule_ids"],
        "missing_compliance_rule_ids": workflow_result["missing_compliance_rule_ids"],
        "unexpected_compliance_rule_ids": workflow_result[
            "unexpected_compliance_rule_ids"
        ],
        "compliance_rule_order_ok": workflow_result["compliance_rule_order_ok"],
        "missing_compliance_results": workflow_result["missing_compliance_results"],
        "actual_actions": action_types,
    }


def setup_case(case: dict) -> None:
    setup_document = case.get("setup_document")
    if setup_document is None:
        return

    response = httpx.post(
        _join_url(_derive_api_base_url(), "/knowledge/documents"),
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

    expected_audit_event = {
        "executed": "action_executed",
        "blocked": "action_blocked",
    }.get(expected_status)
    confirmed_actions = []
    for proposed_action in actions:
        action_id = proposed_action["action_id"]
        response = httpx.post(
            _join_url(
                _derive_api_base_url(),
                f"/agent/actions/{quote(action_id, safe='')}/confirm",
            ),
            json={"user_id": int(case.get("user_id", 1))},
            timeout=30,
            trust_env=False,
        )
        response.raise_for_status()
        confirmed_actions.append(response.json())

    statuses = [action.get("status") for action in confirmed_actions]
    return {
        "ok": all(
            _confirmed_action_matches_expectation(
                action=action,
                expected_status=expected_status,
                expected_audit_event=expected_audit_event,
            )
            for action in confirmed_actions
        ),
        "status": statuses[0] if len(statuses) == 1 else statuses,
    }


def _confirmed_action_matches_expectation(
    *,
    action: dict,
    expected_status: str,
    expected_audit_event: str | None,
) -> bool:
    execution_result = action.get("execution_result")
    audit_event = action.get("audit_event") or {}
    return (
        action.get("status") == expected_status
        and bool(execution_result)
        and (
            expected_audit_event is None
            or audit_event.get("event_type") == expected_audit_event
        )
        and (
            expected_status != "blocked" or execution_result.get("status") == "blocked"
        )
    )


def evaluate_workflow_expectations(case: dict, body: dict) -> dict:
    expected_workflow_type = case.get("expected_workflow_type")
    expected_roles = case.get("expected_approval_roles", [])
    expected_rules = case.get("expected_compliance_rule_ids", [])
    expected_results = case.get("expected_compliance_results", [])
    expects_concrete_approvers = bool(case.get("expected_concrete_approvers"))
    expected_approvers = case.get("expected_approvers", {})

    if (
        expected_workflow_type is None
        and not expected_roles
        and not expected_rules
        and not expected_results
        and not expects_concrete_approvers
        and not expected_approvers
    ):
        return {
            "ok": True,
            "workflow_type": None,
            "workflow_type_ok": True,
            "actual_approval_roles": [],
            "missing_approval_roles": [],
            "unexpected_approval_roles": [],
            "approval_role_order_ok": True,
            "missing_approver_roles": [],
            "wrong_approver_roles": [],
            "actual_compliance_rule_ids": [],
            "missing_compliance_rule_ids": [],
            "unexpected_compliance_rule_ids": [],
            "compliance_rule_order_ok": True,
            "missing_compliance_results": [],
        }

    workflow_type = body.get("workflow_type")
    workflow_type_ok = (
        expected_workflow_type is None or workflow_type == expected_workflow_type
    )
    approval_chain = body.get("approval_chain", [])
    actual_roles = [step.get("role") for step in approval_chain]
    missing_roles = [role for role in expected_roles if role not in actual_roles]
    unexpected_roles = (
        [role for role in actual_roles if role not in expected_roles]
        if expected_roles
        else []
    )
    approval_role_order_ok = not expected_roles or actual_roles == expected_roles
    missing_approver_roles = _find_missing_approver_roles(
        approval_chain=approval_chain,
        expected_roles=expected_roles,
        enabled=expects_concrete_approvers,
    )
    wrong_approver_roles = _find_wrong_approver_roles(
        approval_chain=approval_chain,
        expected_approvers=expected_approvers,
    )
    actual_results = body.get("compliance_results", [])
    actual_rules = [result.get("rule_id") for result in actual_results]
    missing_rules = [
        rule_id for rule_id in expected_rules if rule_id not in actual_rules
    ]
    unexpected_rules = (
        [rule_id for rule_id in actual_rules if rule_id not in expected_rules]
        if expected_rules
        else []
    )
    compliance_rule_order_ok = not expected_rules or actual_rules == expected_rules
    actual_by_rule = {result.get("rule_id"): result for result in actual_results}
    missing_results = [
        missing_result
        for missing_result in (
            _evaluate_expected_compliance_result(expected_result, actual_by_rule)
            for expected_result in expected_results
        )
        if missing_result is not None
    ]

    return {
        "ok": (
            workflow_type_ok
            and not missing_roles
            and not unexpected_roles
            and approval_role_order_ok
            and not missing_approver_roles
            and not wrong_approver_roles
            and not missing_rules
            and not unexpected_rules
            and compliance_rule_order_ok
            and not missing_results
        ),
        "workflow_type": workflow_type,
        "workflow_type_ok": workflow_type_ok,
        "actual_approval_roles": actual_roles,
        "missing_approval_roles": missing_roles,
        "unexpected_approval_roles": unexpected_roles,
        "approval_role_order_ok": approval_role_order_ok,
        "missing_approver_roles": missing_approver_roles,
        "wrong_approver_roles": wrong_approver_roles,
        "actual_compliance_rule_ids": actual_rules,
        "missing_compliance_rule_ids": missing_rules,
        "unexpected_compliance_rule_ids": unexpected_rules,
        "compliance_rule_order_ok": compliance_rule_order_ok,
        "missing_compliance_results": missing_results,
    }


def _find_missing_approver_roles(
    approval_chain: list[dict],
    expected_roles: list[str],
    enabled: bool,
) -> list[str]:
    if not enabled:
        return []

    missing_roles = []
    for role in expected_roles:
        matching_step = next(
            (step for step in approval_chain if step.get("role") == role),
            None,
        )
        if (
            matching_step is None
            or matching_step.get("approver_id") is None
            or not matching_step.get("approver_name")
        ):
            missing_roles.append(role)
    return missing_roles


def _find_wrong_approver_roles(
    approval_chain: list[dict],
    expected_approvers: dict[str, dict],
) -> list[str]:
    wrong_roles = []
    for role, expected in expected_approvers.items():
        matching_step = next(
            (step for step in approval_chain if step.get("role") == role),
            None,
        )
        if matching_step is None:
            wrong_roles.append(role)
            continue

        expected_id = expected.get("approver_id")
        expected_name = expected.get("approver_name")
        if (
            expected_id is not None and matching_step.get("approver_id") != expected_id
        ) or (
            expected_name is not None
            and matching_step.get("approver_name") != expected_name
        ):
            wrong_roles.append(role)
    return wrong_roles


def evaluate_workflow_replay(case: dict, body: dict) -> dict:
    if not case.get("expected_workflow_replay"):
        return {"ok": True, "status": None}

    workflow_id = body.get("workflow_id")
    if not workflow_id:
        return {"ok": False, "status": "missing_workflow_id"}

    response = httpx.get(
        _join_url(
            _derive_api_base_url(), f"/workflows/{quote(str(workflow_id), safe='')}"
        ),
        timeout=30,
        trust_env=False,
    )
    response.raise_for_status()
    workflow = response.json()
    expected_status = case.get("expected_workflow_status", "awaiting_confirmation")
    action_ids = [action["action_id"] for action in body.get("proposed_actions", [])]
    replayed_action_ids = workflow.get("proposed_action_ids", [])
    replayed_trace_steps = [step.get("step") for step in workflow.get("trace", [])]
    missing_action_ids = [
        action_id for action_id in action_ids if action_id not in replayed_action_ids
    ]

    return {
        "ok": (
            workflow.get("workflow_id") == workflow_id
            and workflow.get("status") == expected_status
            and not missing_action_ids
            and "persist_workflow" in replayed_trace_steps
        ),
        "status": workflow.get("status"),
    }


def _evaluate_expected_compliance_result(
    expected_result: dict, actual_by_rule: dict
) -> dict | None:
    rule_id = expected_result["rule_id"]
    actual_result = actual_by_rule.get(rule_id)
    expected_severity = expected_result.get("severity")
    actual_severity = actual_result.get("severity") if actual_result else None
    expected_fields = expected_result.get("required_fields", [])
    actual_fields = actual_result.get("required_fields", []) if actual_result else []
    missing_required_fields = [
        field for field in expected_fields if field not in actual_fields
    ]

    if (
        actual_result is not None
        and (expected_severity is None or actual_severity == expected_severity)
        and not missing_required_fields
    ):
        return None

    missing_result = {"rule_id": rule_id}
    if expected_severity is not None:
        missing_result["expected_severity"] = expected_severity
        missing_result["actual_severity"] = actual_severity
    if expected_fields:
        missing_result["missing_required_fields"] = missing_required_fields
    return missing_result


def _case_url(case: dict) -> str:
    api_path = case.get("api_path")
    if api_path:
        return _join_url(_derive_api_base_url(), api_path)
    if os.getenv("OFFICE_AGENT_API_URL"):
        return API_URL.rstrip("/")
    return _join_url(_derive_api_base_url(), "/agent/message")


def _join_url(base_url: str, api_path: str) -> str:
    return f"{base_url.rstrip('/')}/{api_path.lstrip('/')}"


def _derive_api_base_url() -> str:
    if os.getenv("OFFICE_AGENT_BASE_URL"):
        return API_BASE_URL
    api_url = API_URL.rstrip("/")
    if api_url.endswith("/agent/message"):
        return api_url.removesuffix("/agent/message")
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
        and result["workflow_replay_ok"]
    )
    print(
        json.dumps(
            {"passed": passed, "total": len(results), "results": results},
            ensure_ascii=False,
            indent=2,
        )
    )
    if passed != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
