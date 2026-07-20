import pytest

from evals import run_eval
from evals.run_eval import evaluate_action_lifecycle, evaluate_workflow_expectations


class FakeResponse:
    def __init__(self, body: dict) -> None:
        self._body = body

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._body


def _eval_result(ok: bool) -> dict:
    return {
        "id": "case-ok" if ok else "case-fail",
        "citation_ok": ok,
        "actions_ok": True,
        "document_ok": True,
        "lifecycle_ok": True,
        "workflow_ok": True,
        "workflow_replay_ok": True,
    }


def test_main_exits_nonzero_when_any_case_fails(monkeypatch, capsys):
    monkeypatch.setattr(run_eval, "load_cases", lambda: [{"id": "ok"}, {"id": "fail"}])
    monkeypatch.setattr(
        run_eval,
        "evaluate_case",
        lambda case: _eval_result(case["id"] == "ok"),
    )

    with pytest.raises(SystemExit) as exc_info:
        run_eval.main()

    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert '"passed": 1' in captured.out
    assert '"total": 2' in captured.out


def test_evaluate_case_uploads_setup_document_and_checks_expected_document(monkeypatch):
    calls = []

    def fake_post(url: str, **kwargs):
        calls.append({"url": url, "json": kwargs.get("json")})
        if url.endswith("/knowledge/documents"):
            return FakeResponse(
                {"filename": kwargs["json"]["filename"], "chunk_count": 1}
            )
        return FakeResponse(
            {
                "rag_answer": {
                    "citations": [
                        {
                            "document_name": "加班调休制度.md",
                            "chunk_id": "加班调休制度.md:chunk-1",
                            "quote": "加班调休需要在三个工作日内提交调休申请。",
                        }
                    ]
                },
                "proposed_actions": [],
            }
        )

    monkeypatch.setattr(run_eval.httpx, "post", fake_post)

    result = run_eval.evaluate_case(
        {
            "id": "ingest-001",
            "input": "加班调休怎么申请？",
            "expected_citation": True,
            "expected_actions": [],
            "expected_document": "加班调休制度.md",
            "setup_document": {
                "filename": "加班调休制度.md",
                "text": "加班调休需要在三个工作日内提交调休申请。",
            },
        }
    )

    assert calls[0]["url"].endswith("/knowledge/documents")
    assert result["document_ok"] is True


def test_evaluate_workflow_expectations_checks_procurement_fields():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager", "finance_reviewer"],
            "expected_compliance_rule_ids": ["procurement.amount_threshold"],
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [
                {
                    "role": "department_manager",
                    "approver_id": 4,
                    "approver_name": "Frank Chen",
                },
                {
                    "role": "finance_reviewer",
                    "approver_id": 5,
                    "approver_name": "Fiona Liu",
                },
            ],
            "compliance_results": [
                {"rule_id": "procurement.amount_threshold", "severity": "warning"}
            ],
        },
    )

    assert result["ok"] is True
    assert result["workflow_type"] == "procurement_request"
    assert result["missing_approver_roles"] == []


def test_evaluate_workflow_expectations_requires_concrete_approvers():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager", "finance_reviewer"],
            "expected_concrete_approvers": True,
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [
                {
                    "role": "department_manager",
                    "approver_id": 4,
                    "approver_name": "Frank Chen",
                },
                {"role": "finance_reviewer"},
            ],
            "compliance_results": [],
        },
    )

    assert result["ok"] is False
    assert result["missing_approver_roles"] == ["finance_reviewer"]


def test_evaluate_workflow_expectations_requires_expected_approver_identity():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
            "expected_concrete_approvers": True,
            "expected_approvers": {
                "department_manager": {
                    "approver_id": 4,
                    "approver_name": "Frank Chen",
                }
            },
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [
                {
                    "role": "department_manager",
                    "approver_id": 5,
                    "approver_name": "Fiona Liu",
                }
            ],
            "compliance_results": [],
        },
    )

    assert result["ok"] is False
    assert result["wrong_approver_roles"] == ["department_manager"]


def test_evaluate_workflow_expectations_rejects_extra_approval_roles():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [
                {"role": "department_manager"},
                {"role": "finance_reviewer"},
            ],
            "compliance_results": [],
        },
    )

    assert result["ok"] is False
    assert result["unexpected_approval_roles"] == ["finance_reviewer"]


def test_evaluate_workflow_expectations_rejects_reordered_approval_roles():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": [
                "department_manager",
                "finance_reviewer",
                "procurement_reviewer",
            ],
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [
                {"role": "finance_reviewer"},
                {"role": "department_manager"},
                {"role": "procurement_reviewer"},
            ],
            "compliance_results": [],
        },
    )

    assert result["ok"] is False
    assert result["approval_role_order_ok"] is False


def test_evaluate_workflow_expectations_rejects_unexpected_compliance_rules():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
            "expected_compliance_rule_ids": ["procurement.amount_threshold"],
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [{"role": "department_manager"}],
            "compliance_results": [
                {"rule_id": "procurement.amount_threshold"},
                {"rule_id": "procurement.it_equipment_review"},
            ],
        },
    )

    assert result["ok"] is False
    assert result["unexpected_compliance_rule_ids"] == [
        "procurement.it_equipment_review"
    ]


def test_evaluate_workflow_expectations_rejects_duplicate_compliance_rules():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
            "expected_compliance_rule_ids": ["procurement.amount_threshold"],
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [{"role": "department_manager"}],
            "compliance_results": [
                {"rule_id": "procurement.amount_threshold"},
                {"rule_id": "procurement.amount_threshold"},
            ],
        },
    )

    assert result["ok"] is False
    assert result["compliance_rule_order_ok"] is False


def test_evaluate_action_lifecycle_accepts_blocked_confirmation(monkeypatch):
    calls = []

    def fake_post(url: str, **kwargs):
        calls.append({"url": url, "json": kwargs.get("json")})
        return FakeResponse(
            {
                "status": "blocked",
                "execution_result": {
                    "status": "blocked",
                    "reason": "Procurement request requires vendor and quote before confirmation",
                },
                "audit_event": {"event_type": "action_blocked"},
            }
        )

    monkeypatch.setattr(run_eval.httpx, "post", fake_post)

    result = evaluate_action_lifecycle(
        {"expected_confirm_status": "blocked"},
        {"proposed_actions": [{"action_id": "blocked-action-1"}]},
    )

    assert calls[0]["url"].endswith("/agent/actions/blocked-action-1/confirm")
    assert calls[0]["json"] == {"user_id": 1}
    assert result["ok"] is True
    assert result["status"] == "blocked"


def test_evaluate_action_lifecycle_confirms_every_proposed_action(monkeypatch):
    calls = []

    def fake_post(url: str, **kwargs):
        calls.append({"url": url, "json": kwargs.get("json")})
        return FakeResponse(
            {
                "status": "executed",
                "execution_result": {"status": "created"},
                "audit_event": {"event_type": "action_executed"},
            }
        )

    monkeypatch.setattr(run_eval.httpx, "post", fake_post)

    result = evaluate_action_lifecycle(
        {"expected_confirm_status": "executed"},
        {
            "proposed_actions": [
                {"action_id": "leave-action-1"},
                {"action_id": "todo-action-2"},
            ]
        },
    )

    assert result["ok"] is True
    assert result["status"] == ["executed", "executed"]
    assert [call["url"].rsplit("/", 2)[-2] for call in calls] == [
        "leave-action-1",
        "todo-action-2",
    ]
    assert all(call["json"] == {"user_id": 1} for call in calls)


def test_evaluate_case_uses_case_api_path_for_workflow(monkeypatch):
    calls = []

    def fake_post(url: str, **kwargs):
        calls.append({"url": url, "json": kwargs.get("json")})
        return FakeResponse(
            {
                "workflow_type": "procurement_request",
                "approval_chain": [{"role": "department_manager"}],
                "compliance_results": [{"rule_id": "procurement.amount_threshold"}],
                "rag_answer": {"citations": []},
                "proposed_actions": [
                    {
                        "action_type": "create_procurement_request",
                        "action_id": "action-1",
                    }
                ],
            }
        )

    monkeypatch.setattr(run_eval.httpx, "post", fake_post)

    result = run_eval.evaluate_case(
        {
            "id": "procurement-high-it-001",
            "api_path": "/workflows/analyze",
            "input": "我想采购 3 台 MacBook Pro，预算 6 万。",
            "expected_citation": False,
            "expected_actions": ["create_procurement_request"],
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
            "expected_compliance_rule_ids": ["procurement.amount_threshold"],
        }
    )

    assert calls[0]["url"].endswith("/workflows/analyze")
    assert result["workflow_ok"] is True


def test_evaluate_case_checks_persisted_workflow_replay(monkeypatch):
    calls = []

    def fake_post(url: str, **kwargs):
        calls.append({"method": "POST", "url": url, "json": kwargs.get("json")})
        return FakeResponse(
            {
                "workflow_id": "wf-action-1",
                "workflow_type": "procurement_request",
                "approval_chain": [{"role": "department_manager"}],
                "compliance_results": [{"rule_id": "procurement.amount_threshold"}],
                "rag_answer": {"citations": []},
                "proposed_actions": [
                    {
                        "action_type": "create_procurement_request",
                        "action_id": "action-1",
                    }
                ],
            }
        )

    def fake_get(url: str, **kwargs):
        calls.append({"method": "GET", "url": url, "json": kwargs.get("json")})
        return FakeResponse(
            {
                "workflow_id": "wf-action-1",
                "status": "awaiting_confirmation",
                "proposed_action_ids": ["action-1"],
                "trace": [
                    {"step": "classify_intent", "status": "success"},
                    {"step": "persist_workflow", "status": "success"},
                ],
            }
        )

    monkeypatch.setattr(run_eval.httpx, "post", fake_post)
    monkeypatch.setattr(run_eval.httpx, "get", fake_get)

    result = run_eval.evaluate_case(
        {
            "id": "procurement-high-it-001",
            "api_path": "/workflows/analyze",
            "input": "我想采购 3 台 MacBook Pro，预算 6 万。",
            "expected_citation": False,
            "expected_actions": ["create_procurement_request"],
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
            "expected_compliance_rule_ids": ["procurement.amount_threshold"],
            "expected_workflow_replay": True,
        }
    )

    assert calls[1]["method"] == "GET"
    assert calls[1]["url"].endswith("/workflows/wf-action-1")
    assert result["workflow_replay_ok"] is True


def test_evaluate_workflow_replay_requires_persist_workflow_trace(monkeypatch):
    def fake_get(url: str, **kwargs):
        _ = url, kwargs
        return FakeResponse(
            {
                "workflow_id": "wf-action-1",
                "status": "awaiting_confirmation",
                "proposed_action_ids": ["action-1"],
                "trace": [{"step": "classify_intent", "status": "success"}],
            }
        )

    monkeypatch.setattr(run_eval.httpx, "get", fake_get)

    result = run_eval.evaluate_workflow_replay(
        {"expected_workflow_replay": True},
        {
            "workflow_id": "wf-action-1",
            "proposed_actions": [{"action_id": "action-1"}],
        },
    )

    assert result["ok"] is False


def test_evaluate_case_normalizes_base_url_and_api_path(monkeypatch):
    calls = []

    def fake_post(url: str, **kwargs):
        calls.append({"url": url, "json": kwargs.get("json")})
        return FakeResponse(
            {
                "workflow_type": "procurement_request",
                "approval_chain": [{"role": "department_manager"}],
                "compliance_results": [{"rule_id": "procurement.amount_threshold"}],
                "rag_answer": {"citations": []},
                "proposed_actions": [
                    {
                        "action_type": "create_procurement_request",
                        "action_id": "action-1",
                    }
                ],
            }
        )

    monkeypatch.setenv("OFFICE_AGENT_BASE_URL", "http://127.0.0.1:8002/")
    monkeypatch.setattr(run_eval, "API_BASE_URL", "http://127.0.0.1:8002/")
    monkeypatch.setattr(run_eval.httpx, "post", fake_post)

    run_eval.evaluate_case(
        {
            "id": "procurement-high-it-001",
            "api_path": "/workflows/analyze",
            "input": "我想采购 3 台 MacBook Pro，预算 6 万。",
            "expected_citation": False,
            "expected_actions": ["create_procurement_request"],
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
            "expected_compliance_rule_ids": ["procurement.amount_threshold"],
        }
    )

    assert calls[0]["url"] == "http://127.0.0.1:8002/workflows/analyze"


def test_evaluate_case_normalizes_api_url_without_api_path(monkeypatch):
    calls = []

    def fake_post(url: str, **kwargs):
        calls.append({"url": url, "json": kwargs.get("json")})
        return FakeResponse(
            {
                "workflow_type": None,
                "approval_chain": [],
                "compliance_results": [],
                "rag_answer": {"citations": []},
                "proposed_actions": [],
            }
        )

    monkeypatch.setenv("OFFICE_AGENT_API_URL", "http://127.0.0.1:8002/agent/message/")
    monkeypatch.setattr(run_eval, "API_URL", "http://127.0.0.1:8002/agent/message/")
    monkeypatch.setattr(run_eval.httpx, "post", fake_post)

    run_eval.evaluate_case(
        {
            "id": "policy-001",
            "input": "病假怎么申请？",
            "expected_citation": False,
            "expected_actions": [],
        }
    )

    assert calls[0]["url"] == "http://127.0.0.1:8002/agent/message"


def test_evaluate_workflow_expectations_checks_compliance_result_details():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
            "expected_compliance_rule_ids": ["procurement.missing_materials"],
            "expected_compliance_results": [
                {
                    "rule_id": "procurement.missing_materials",
                    "severity": "block",
                    "required_fields": ["vendor", "quote"],
                }
            ],
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [{"role": "department_manager"}],
            "compliance_results": [
                {
                    "rule_id": "procurement.missing_materials",
                    "severity": "pass",
                    "required_fields": [],
                }
            ],
        },
    )

    assert result["ok"] is False
    assert result["workflow_type_ok"] is True
    assert result["actual_approval_roles"] == ["department_manager"]
    assert result["missing_approval_roles"] == []
    assert result["actual_compliance_rule_ids"] == ["procurement.missing_materials"]
    assert result["missing_compliance_rule_ids"] == []
    assert result["missing_compliance_results"] == [
        {
            "rule_id": "procurement.missing_materials",
            "expected_severity": "block",
            "actual_severity": "pass",
            "missing_required_fields": ["vendor", "quote"],
        }
    ]


def test_evaluate_workflow_expectations_accepts_matching_compliance_result_details():
    result = evaluate_workflow_expectations(
        case={
            "expected_workflow_type": "procurement_request",
            "expected_approval_roles": ["department_manager"],
            "expected_compliance_rule_ids": ["procurement.missing_materials"],
            "expected_compliance_results": [
                {
                    "rule_id": "procurement.missing_materials",
                    "severity": "warning",
                    "required_fields": ["vendor", "quote"],
                }
            ],
        },
        body={
            "workflow_type": "procurement_request",
            "approval_chain": [{"role": "department_manager"}],
            "compliance_results": [
                {
                    "rule_id": "procurement.missing_materials",
                    "severity": "warning",
                    "required_fields": ["vendor", "quote"],
                }
            ],
        },
    )

    assert result["ok"] is True
    assert result["missing_compliance_results"] == []
