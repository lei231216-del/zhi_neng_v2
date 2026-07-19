from evals import run_eval
from evals.run_eval import evaluate_workflow_expectations


class FakeResponse:
    def __init__(self, body: dict) -> None:
        self._body = body

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._body


def test_evaluate_case_uploads_setup_document_and_checks_expected_document(monkeypatch):
    calls = []

    def fake_post(url: str, **kwargs):
        calls.append({"url": url, "json": kwargs.get("json")})
        if url.endswith("/knowledge/documents"):
            return FakeResponse({"filename": kwargs["json"]["filename"], "chunk_count": 1})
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
                {"role": "department_manager"},
                {"role": "finance_reviewer"},
            ],
            "compliance_results": [
                {"rule_id": "procurement.amount_threshold", "severity": "warning"}
            ],
        },
    )

    assert result["ok"] is True
    assert result["workflow_type"] == "procurement_request"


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
                    {"action_type": "create_procurement_request", "action_id": "action-1"}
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
                    {"action_type": "create_procurement_request", "action_id": "action-1"}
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
