# Phase 4 Procurement Workflow Backbone Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the backend procurement compliance workflow backbone: structured extraction, policy-backed analysis, deterministic compliance checks, approval-chain planning, proposed procurement action, and HTTP/eval coverage.

**Architecture:** Add a procurement workflow layer beside the existing leave workflow without breaking `/agent/message`. The new `/workflows/analyze` endpoint coordinates small services: intent/template resolution, procurement field extraction, policy retrieval through the existing LlamaIndex boundary, deterministic compliance rules, approval planning, action proposal registration, and trace/audit output. Procurement action confirmation remains safety-gated: actions with missing vendor or quote are rejected during confirmation until the request is ready.

**Tech Stack:** FastAPI, Pydantic, SQLModel action persistence, LlamaIndex Core with deterministic local retrieval, pytest, ruff, JSONL eval runner.

---

## File Structure

- Create `apps/api/app/domain/procurement.py`
  - Pydantic DTOs and enums for procurement workflow analysis.
- Create `apps/api/app/services/procurement_extractor.py`
  - Deterministic Chinese text extraction for the demo procurement request.
- Create `apps/api/app/services/procurement_compliance.py`
  - Deterministic procurement rule engine and approval-chain planner.
- Create `apps/api/app/services/procurement_service.py`
  - Procurement action builder and confirmation-time execution guard.
- Create `apps/api/app/services/workflow_service.py`
  - Orchestrates procurement analysis and action registration.
- Create `apps/api/app/routers/workflows.py`
  - Adds `POST /workflows/analyze`.
- Modify `apps/api/app/main.py`
  - Include the workflows router.
- Modify `apps/api/app/domain/agent.py`
  - Add `create_procurement_request` to `AgentActionType`.
- Modify `apps/api/app/services/action_service.py`
  - Execute ready procurement actions and block missing-material actions.
- Modify `apps/api/app/services/knowledge_base_service.py`
  - Add procurement, budget, and IT equipment seed policies.
- Modify `apps/api/app/services/policy_index.py`
  - Add finance/procurement lexical weights for stable retrieval.
- Modify `evals/run_eval.py`
  - Support workflow endpoint cases and workflow-specific assertions.
- Modify `evals/cases/office_agent_cases.jsonl`
  - Add procurement workflow eval cases.
- Modify docs:
  - `README.md`
  - `docs/architecture.md`
  - `docs/demo-script.md`
  - `docs/evaluation.md`
- Add tests:
  - `apps/api/app/tests/test_procurement_extractor.py`
  - `apps/api/app/tests/test_procurement_compliance.py`
  - `apps/api/app/tests/test_procurement_policy_retrieval.py`
  - `apps/api/app/tests/test_workflow_analysis.py`
  - `apps/api/app/tests/test_procurement_action_lifecycle.py`
  - `apps/api/app/tests/test_workflows_route.py`

---

### Task 1: Procurement DTOs And Field Extraction

**Files:**
- Create: `apps/api/app/domain/procurement.py`
- Create: `apps/api/app/services/procurement_extractor.py`
- Test: `apps/api/app/tests/test_procurement_extractor.py`

- [ ] **Step 1: Write failing extractor tests**

Create `apps/api/app/tests/test_procurement_extractor.py`:

```python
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
    assert "estimated_amount" in draft.missing_fields
    assert "department" in draft.missing_fields
```

- [ ] **Step 2: Run extractor tests to verify RED**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_procurement_extractor.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.procurement_extractor'`.

- [ ] **Step 3: Create procurement DTOs**

Create `apps/api/app/domain/procurement.py`:

```python
from enum import StrEnum

from pydantic import BaseModel, Field

from app.services.rag_service import Citation


class WorkflowType(StrEnum):
    PROCUREMENT_REQUEST = "procurement_request"
    REIMBURSEMENT_REQUEST = "reimbursement_request"


class ComplianceSeverity(StrEnum):
    PASS = "pass"
    WARNING = "warning"
    BLOCK = "block"


class ApprovalRole(StrEnum):
    DEPARTMENT_MANAGER = "department_manager"
    FINANCE_REVIEWER = "finance_reviewer"
    PROCUREMENT_REVIEWER = "procurement_reviewer"
    GENERAL_MANAGER = "general_manager"


class ProcurementRequestDraft(BaseModel):
    item_name: str | None = None
    quantity: int | None = None
    estimated_amount: int | None = None
    department: str | None = None
    business_purpose: str | None = None
    vendor: str | None = None
    quote: str | None = None
    requested_by: str
    missing_fields: list[str] = Field(default_factory=list)


class ComplianceCheckResult(BaseModel):
    rule_id: str
    severity: ComplianceSeverity
    message: str
    evidence: list[str] = Field(default_factory=list)
    required_fields: list[str] = Field(default_factory=list)
    suggested_next_step: str


class ApprovalStep(BaseModel):
    role: ApprovalRole
    reason: str


class WorkflowAnalysisResult(BaseModel):
    workflow_id: str
    workflow_type: WorkflowType
    session_id: str
    user_id: int
    draft: ProcurementRequestDraft
    rag_answer: dict[str, object]
    citations: list[Citation]
    compliance_results: list[ComplianceCheckResult]
    approval_chain: list[ApprovalStep]
    proposed_actions: list[dict[str, object]]
    trace: list[dict[str, object]]
    audit_events: list[dict[str, object]]
```

- [ ] **Step 4: Implement deterministic procurement extraction**

Create `apps/api/app/services/procurement_extractor.py`:

```python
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

    match = re.search(r"采购\s*(\S+)", message)
    if match:
        item_name = match.group(1).strip("，。,. ")
        return item_name or None
    return None


def _extract_quantity(message: str) -> int | None:
    match = re.search(r"(\d+)\s*[台个件]", message)
    if match:
        return int(match.group(1))
    return None


def _extract_amount(message: str) -> int | None:
    wan_match = re.search(r"(?:预算|金额)?\s*(\d+(?:\.\d+)?)\s*万", message)
    if wan_match:
        return int(float(wan_match.group(1)) * 10000)

    yuan_match = re.search(r"(?:预算|金额)\s*(\d{4,})", message)
    if yuan_match:
        return int(yuan_match.group(1))
    return None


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
    match = re.search(r"供应商[:：]?\s*([\w\u4e00-\u9fffA-Za-z ]+)", message)
    if match:
        return match.group(1).strip("，。,. ")
    return None


def _extract_quote(message: str) -> str | None:
    if "报价" in message or "quote" in message.lower():
        return "provided"
    return None


def _missing_fields(draft: ProcurementRequestDraft) -> list[str]:
    missing = []
    for field_name in CORE_REQUIRED_FIELDS + MATERIAL_REQUIRED_FIELDS:
        if getattr(draft, field_name) in (None, ""):
            missing.append(field_name)
    return missing
```

- [ ] **Step 5: Verify extractor tests pass**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_procurement_extractor.py -v
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/ruff check app
```

Expected: `2 passed` for extractor tests and ruff reports `All checks passed!`.

- [ ] **Step 6: Commit procurement extraction**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/domain/procurement.py apps/api/app/services/procurement_extractor.py apps/api/app/tests/test_procurement_extractor.py
git commit -m "feat: extract procurement request drafts"
```

---

### Task 2: Procurement Compliance Rules And Approval Planner

**Files:**
- Create: `apps/api/app/services/procurement_compliance.py`
- Test: `apps/api/app/tests/test_procurement_compliance.py`

- [ ] **Step 1: Write failing compliance tests**

Create `apps/api/app/tests/test_procurement_compliance.py`:

```python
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
```

- [ ] **Step 2: Run compliance tests to verify RED**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_procurement_compliance.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.procurement_compliance'`.

- [ ] **Step 3: Implement compliance rules and approval planner**

Create `apps/api/app/services/procurement_compliance.py`:

```python
from app.domain.procurement import (
    ApprovalRole,
    ApprovalStep,
    ComplianceCheckResult,
    ComplianceSeverity,
    ProcurementRequestDraft,
)


IT_EQUIPMENT_TERMS = ["MacBook", "电脑", "笔记本", "服务器", "显示器"]


def evaluate_procurement_compliance(
    draft: ProcurementRequestDraft,
) -> list[ComplianceCheckResult]:
    return [
        _amount_threshold_rule(draft),
        _it_equipment_review_rule(draft),
        _missing_materials_rule(draft),
        _self_approval_rule(),
    ]


def plan_procurement_approval_chain(
    draft: ProcurementRequestDraft,
    compliance_results: list[ComplianceCheckResult],
) -> list[ApprovalStep]:
    roles = [ApprovalRole.DEPARTMENT_MANAGER]

    if draft.estimated_amount is not None and draft.estimated_amount >= 10000:
        roles.append(ApprovalRole.FINANCE_REVIEWER)

    if _is_it_equipment(draft.item_name):
        roles.append(ApprovalRole.PROCUREMENT_REVIEWER)

    if draft.estimated_amount is not None and draft.estimated_amount > 50000:
        roles.append(ApprovalRole.GENERAL_MANAGER)

    reasons = {
        ApprovalRole.DEPARTMENT_MANAGER: "Business necessity and department budget",
        ApprovalRole.FINANCE_REVIEWER: "Amount reaches finance review threshold",
        ApprovalRole.PROCUREMENT_REVIEWER: "IT equipment purchase requires procurement review",
        ApprovalRole.GENERAL_MANAGER: "Amount exceeds 50000",
    }
    unique_roles = list(dict.fromkeys(roles))
    return [ApprovalStep(role=role, reason=reasons[role]) for role in unique_roles]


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
    material_fields = [field for field in ["vendor", "quote"] if field in draft.missing_fields]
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


def _self_approval_rule() -> ComplianceCheckResult:
    return ComplianceCheckResult(
        rule_id="procurement.self_approval_block",
        severity=ComplianceSeverity.PASS,
        message="申请人不会作为唯一审批人。",
        evidence=["采购申请必须经过独立审批人。"],
        required_fields=[],
        suggested_next_step="保持独立审批链。",
    )


def _is_it_equipment(item_name: str | None) -> bool:
    if item_name is None:
        return False
    return any(term in item_name for term in IT_EQUIPMENT_TERMS)
```

- [ ] **Step 4: Verify compliance tests pass**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_procurement_compliance.py -v
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/ruff check app
```

Expected: `2 passed` for compliance tests and ruff reports `All checks passed!`.

- [ ] **Step 5: Commit compliance rules**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/services/procurement_compliance.py apps/api/app/tests/test_procurement_compliance.py
git commit -m "feat: add procurement compliance rules"
```

---

### Task 3: Procurement Policy Retrieval Seed

**Files:**
- Modify: `apps/api/app/services/knowledge_base_service.py`
- Modify: `apps/api/app/services/policy_index.py`
- Test: `apps/api/app/tests/test_procurement_policy_retrieval.py`

- [ ] **Step 1: Write failing procurement retrieval test**

Create `apps/api/app/tests/test_procurement_policy_retrieval.py`:

```python
from app.core.database import reset_database
from app.services.knowledge_base_service import KnowledgeBaseService


def setup_function() -> None:
    reset_database()


def test_procurement_policy_is_seeded_and_retrieved_with_citation():
    knowledge_base = KnowledgeBaseService()

    answer = knowledge_base.query("MacBook Pro 预算 6 万采购需要哪些审批？")

    assert answer.citations
    assert answer.citations[0].document_name in {"采购制度.pdf", "预算制度.pdf", "IT设备采购制度.pdf"}
    assert any("采购" in citation.quote or "预算" in citation.quote for citation in answer.citations)
```

- [ ] **Step 2: Run retrieval test to verify RED**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_procurement_policy_retrieval.py -v
```

Expected: FAIL because the seed knowledge base only contains `员工手册.pdf`.

- [ ] **Step 3: Add procurement seed policies**

Modify `apps/api/app/services/knowledge_base_service.py` so `SEED_DOCUMENTS` contains these documents:

```python
SEED_DOCUMENTS = [
    PolicyDocument(
        document_name="员工手册.pdf",
        text=(
            "病假需要提交请假审批，说明病假原因，并等待主管审批。\n"
            "年假申请需要提前两个工作日提交，并确认项目交接人。\n"
            "远程办公需要同步直属主管，并在日程中标注在线时间。"
        ),
    ),
    PolicyDocument(
        document_name="采购制度.pdf",
        text=(
            "采购金额低于10000元时，由部门负责人审批。\n"
            "采购金额10000元至50000元时，需要部门负责人和财务审批。\n"
            "采购金额超过50000元时，需要部门负责人、财务、采购和总经理审批。\n"
            "采购申请确认前需要提供供应商和报价材料。"
        ),
    ),
    PolicyDocument(
        document_name="预算制度.pdf",
        text=(
            "部门预算内采购需要说明业务用途，并关联部门预算科目。\n"
            "超过预算或预算科目不明确的采购，需要财务复核后才能提交审批。"
        ),
    ),
    PolicyDocument(
        document_name="IT设备采购制度.pdf",
        text=(
            "笔记本电脑、服务器、显示器等IT设备采购需要采购专员复核。\n"
            "IT设备到货后需要完成资产登记，并关联使用部门和使用人。"
        ),
    ),
]
```

- [ ] **Step 4: Add procurement lexical weights**

Modify `apps/api/app/services/policy_index.py` by extending `POLICY_TERM_WEIGHTS`:

```python
POLICY_TERM_WEIGHTS = {
    "采购": 50,
    "预算": 36,
    "金额": 24,
    "供应商": 22,
    "报价": 22,
    "MacBook": 28,
    "电脑": 28,
    "笔记本": 28,
    "IT": 28,
    "设备": 20,
    "总经理": 18,
    "财务": 18,
    "病假": 40,
    "年假": 40,
    "远程办公": 40,
    "请假": 12,
    "申请": 8,
    "审批": 6,
    "主管": 4,
    "提交": 4,
    "提醒": 4,
}
```

- [ ] **Step 5: Verify retrieval tests pass and old retrieval stays stable**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_procurement_policy_retrieval.py app/tests/test_policy_index.py app/tests/test_rag_service.py -v
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/ruff check app
```

Expected: selected retrieval tests pass and ruff reports `All checks passed!`.

- [ ] **Step 6: Commit procurement policy seed**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/services/knowledge_base_service.py apps/api/app/services/policy_index.py apps/api/app/tests/test_procurement_policy_retrieval.py
git commit -m "feat: seed procurement policy retrieval"
```

---

### Task 4: Workflow Analysis Service And API

**Files:**
- Create: `apps/api/app/services/procurement_service.py`
- Modify: `apps/api/app/domain/agent.py`
- Create: `apps/api/app/services/workflow_service.py`
- Create: `apps/api/app/routers/workflows.py`
- Modify: `apps/api/app/main.py`
- Test: `apps/api/app/tests/test_workflow_analysis.py`
- Test: `apps/api/app/tests/test_workflows_route.py`

- [ ] **Step 1: Write failing workflow service test**

Create `apps/api/app/tests/test_workflow_analysis.py`:

```python
from app.core.database import reset_database
from app.domain.procurement import ApprovalRole, WorkflowType
from app.repositories.actions import get_action_by_action_id
from app.services.workflow_service import WorkflowAnalysisService


def setup_function() -> None:
    reset_database()


def test_analyze_procurement_request_returns_compliance_chain_and_registered_action():
    result = WorkflowAnalysisService().analyze(
        session_id="proc-flow-1",
        user_id=1,
        message="我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
    )

    assert result.workflow_type == WorkflowType.PROCUREMENT_REQUEST
    assert result.draft.item_name == "MacBook Pro"
    assert result.draft.estimated_amount == 60000
    assert result.citations
    assert [step.role for step in result.approval_chain] == [
        ApprovalRole.DEPARTMENT_MANAGER,
        ApprovalRole.FINANCE_REVIEWER,
        ApprovalRole.PROCUREMENT_REVIEWER,
        ApprovalRole.GENERAL_MANAGER,
    ]
    assert result.proposed_actions[0]["action_type"] == "create_procurement_request"
    assert result.proposed_actions[0]["status"] == "proposed"
    assert get_action_by_action_id(result.proposed_actions[0]["action_id"]) is not None
    assert [step["step"] for step in result.trace] == [
        "classify_intent",
        "extract_fields",
        "retrieve_policy",
        "run_compliance",
        "plan_approval_chain",
        "propose_actions",
    ]
    assert result.audit_events[0]["event_type"] == "agent_trace"
```

- [ ] **Step 2: Write failing route test**

Create `apps/api/app/tests/test_workflows_route.py`:

```python
from fastapi.testclient import TestClient

from app.core.database import reset_database
from app.main import app


def setup_function() -> None:
    reset_database()


def test_workflows_analyze_route_returns_procurement_analysis():
    client = TestClient(app)

    response = client.post(
        "/workflows/analyze",
        json={
            "session_id": "proc-route-1",
            "user_id": 1,
            "message": "我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["workflow_type"] == "procurement_request"
    assert body["draft"]["item_name"] == "MacBook Pro"
    assert body["proposed_actions"][0]["action_type"] == "create_procurement_request"
    assert body["approval_chain"][-1]["role"] == "general_manager"
```

- [ ] **Step 3: Run workflow tests to verify RED**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_workflow_analysis.py app/tests/test_workflows_route.py -v
```

Expected: FAIL because `app.services.workflow_service` and `/workflows/analyze` do not exist.

- [ ] **Step 4: Add procurement action builder and action type**

Create `apps/api/app/services/procurement_service.py` with the action builder used by workflow analysis:

```python
from app.domain.procurement import (
    ApprovalStep,
    ComplianceCheckResult,
    ProcurementRequestDraft,
)


def build_create_procurement_action(
    draft: ProcurementRequestDraft,
    approval_chain: list[ApprovalStep],
    compliance_results: list[ComplianceCheckResult],
) -> dict[str, object]:
    item_name = draft.item_name or "未命名采购"
    amount = draft.estimated_amount or 0
    return {
        "action_type": "create_procurement_request",
        "summary": f"创建采购申请：{item_name}，预计金额 {amount} 元",
        "payload": {
            "draft": draft.model_dump(),
            "approval_chain": [step.model_dump() for step in approval_chain],
            "compliance_results": [result.model_dump() for result in compliance_results],
        },
        "requires_confirmation": True,
    }
```

Modify `apps/api/app/domain/agent.py`:

```python
class AgentActionType(StrEnum):
    CREATE_TODO = "create_todo"
    CREATE_LEAVE_APPROVAL = "create_leave_approval"
    CREATE_PROCUREMENT_REQUEST = "create_procurement_request"
```

- [ ] **Step 5: Implement workflow analysis service**

Create `apps/api/app/services/workflow_service.py`:

```python
from app.domain.procurement import WorkflowAnalysisResult, WorkflowType
from app.services.action_service import register_proposed_actions
from app.services.audit_service import build_trace_event
from app.services.procurement_compliance import (
    evaluate_procurement_compliance,
    plan_procurement_approval_chain,
)
from app.services.procurement_extractor import extract_procurement_request
from app.services.procurement_service import build_create_procurement_action
from app.services.rag_service import RagService


class WorkflowAnalysisService:
    def analyze(self, session_id: str, user_id: int, message: str) -> WorkflowAnalysisResult:
        workflow_type = _classify_workflow(message)
        if workflow_type != WorkflowType.PROCUREMENT_REQUEST:
            raise ValueError("Only procurement workflow analysis is supported in Phase 4")

        draft = extract_procurement_request(message=message, requested_by="Alice Zhang")
        rag_answer = RagService().query_policy(f"{message} 采购 预算 IT设备 审批 金额")
        compliance_results = evaluate_procurement_compliance(draft)
        approval_chain = plan_procurement_approval_chain(draft, compliance_results)
        proposed_actions = register_proposed_actions(
            session_id=session_id,
            actions=[
                build_create_procurement_action(
                    draft=draft,
                    approval_chain=approval_chain,
                    compliance_results=compliance_results,
                )
            ],
        )
        trace = [
            {"step": "classify_intent", "status": "success", "workflow_type": workflow_type},
            {"step": "extract_fields", "status": "success", "missing_fields": draft.missing_fields},
            {"step": "retrieve_policy", "status": "success", "citation_count": len(rag_answer.citations)},
            {"step": "run_compliance", "status": "success", "rule_count": len(compliance_results)},
            {"step": "plan_approval_chain", "status": "success", "approval_count": len(approval_chain)},
            {"step": "propose_actions", "status": "success", "count": len(proposed_actions)},
        ]
        audit_events = [build_trace_event(session_id, trace)]

        return WorkflowAnalysisResult(
            workflow_id=f"{session_id}-procurement",
            workflow_type=workflow_type,
            session_id=session_id,
            user_id=user_id,
            draft=draft,
            rag_answer=rag_answer.model_dump(),
            citations=rag_answer.citations,
            compliance_results=compliance_results,
            approval_chain=approval_chain,
            proposed_actions=proposed_actions,
            trace=trace,
            audit_events=audit_events,
        )


def _classify_workflow(message: str) -> WorkflowType:
    procurement_keywords = ["采购", "购买", "预算", "供应商", "报价", "设备", "MacBook"]
    if any(keyword in message for keyword in procurement_keywords):
        return WorkflowType.PROCUREMENT_REQUEST
    return WorkflowType.REIMBURSEMENT_REQUEST
```

- [ ] **Step 6: Implement workflows router**

Create `apps/api/app/routers/workflows.py`:

```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.workflow_service import WorkflowAnalysisService


router = APIRouter(prefix="/workflows", tags=["workflows"])


class WorkflowAnalyzeRequest(BaseModel):
    session_id: str
    user_id: int
    message: str
    workflow_type: str | None = None


@router.post("/analyze")
def analyze_workflow(request: WorkflowAnalyzeRequest) -> dict[str, object]:
    try:
        result = WorkflowAnalysisService().analyze(
            session_id=request.session_id,
            user_id=request.user_id,
            message=request.message,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return result.model_dump()
```

Modify `apps/api/app/main.py`:

```python
from app.routers import agent, approvals, audit, auth, documents, organization, todos, workflows
```

and include the router after `agent.router`:

```python
app.include_router(workflows.router)
```

- [ ] **Step 7: Verify workflow tests pass**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_workflow_analysis.py app/tests/test_workflows_route.py -v
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/ruff check app
```

Expected: workflow tests pass and ruff reports `All checks passed!`.

- [ ] **Step 8: Commit workflow analysis API**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/services/procurement_service.py apps/api/app/domain/agent.py apps/api/app/services/workflow_service.py apps/api/app/routers/workflows.py apps/api/app/main.py apps/api/app/tests/test_workflow_analysis.py apps/api/app/tests/test_workflows_route.py
git commit -m "feat: analyze procurement workflows"
```

---

### Task 5: Procurement Action Lifecycle Safety

**Files:**
- Modify: `apps/api/app/services/procurement_service.py`
- Modify: `apps/api/app/services/action_service.py`
- Test: `apps/api/app/tests/test_procurement_action_lifecycle.py`

- [ ] **Step 1: Write failing procurement action lifecycle tests**

Create `apps/api/app/tests/test_procurement_action_lifecycle.py`:

```python
import pytest

from app.core.database import reset_database
from app.domain.procurement import (
    ApprovalRole,
    ApprovalStep,
    ComplianceCheckResult,
    ComplianceSeverity,
    ProcurementRequestDraft,
)
from app.services.action_service import confirm_action, register_proposed_actions
from app.services.procurement_service import build_create_procurement_action


def setup_function() -> None:
    reset_database()


def test_ready_procurement_action_executes_to_submitted_for_approval():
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
    actions = register_proposed_actions(
        session_id="proc-action-ready",
        actions=[
            build_create_procurement_action(
                draft=draft,
                approval_chain=[
                    ApprovalStep(
                        role=ApprovalRole.DEPARTMENT_MANAGER,
                        reason="Business necessity and department budget",
                    )
                ],
                compliance_results=[
                    ComplianceCheckResult(
                        rule_id="procurement.amount_threshold",
                        severity=ComplianceSeverity.PASS,
                        message="采购金额低于 10000 元，部门负责人审批即可。",
                        evidence=["采购金额低于 10000 元时，由部门负责人审批。"],
                        required_fields=[],
                        suggested_next_step="生成部门负责人审批节点。",
                    )
                ],
            )
        ],
    )

    result = confirm_action(actions[0]["action_id"])

    assert result["status"] == "executed"
    assert result["execution_result"]["request_type"] == "procurement"
    assert result["execution_result"]["status"] == "submitted_for_approval"
    assert result["execution_result"]["approval_chain"][0]["role"] == "department_manager"


def test_procurement_action_with_missing_vendor_or_quote_is_blocked_on_confirmation():
    draft = ProcurementRequestDraft(
        item_name="MacBook Pro",
        quantity=3,
        estimated_amount=60000,
        department="算法组",
        business_purpose="给算法组新同事使用",
        requested_by="Alice Zhang",
        missing_fields=["vendor", "quote"],
    )
    actions = register_proposed_actions(
        session_id="proc-action-missing",
        actions=[
            build_create_procurement_action(
                draft=draft,
                approval_chain=[
                    ApprovalStep(
                        role=ApprovalRole.DEPARTMENT_MANAGER,
                        reason="Business necessity and department budget",
                    )
                ],
                compliance_results=[],
            )
        ],
    )

    with pytest.raises(ValueError, match="vendor and quote"):
        confirm_action(actions[0]["action_id"])
```

- [ ] **Step 2: Run lifecycle tests to verify RED**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_procurement_action_lifecycle.py -v
```

Expected: FAIL because `build_procurement_request_result` does not exist and `action_service._execute_action` does not handle `create_procurement_request`.

- [ ] **Step 3: Extend procurement action service with confirmation result**

Modify `apps/api/app/services/procurement_service.py` so the full file contains:

```python
from app.domain.procurement import (
    ApprovalStep,
    ComplianceCheckResult,
    ProcurementRequestDraft,
)


def build_create_procurement_action(
    draft: ProcurementRequestDraft,
    approval_chain: list[ApprovalStep],
    compliance_results: list[ComplianceCheckResult],
) -> dict[str, object]:
    item_name = draft.item_name or "未命名采购"
    amount = draft.estimated_amount or 0
    return {
        "action_type": "create_procurement_request",
        "summary": f"创建采购申请：{item_name}，预计金额 {amount} 元",
        "payload": {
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

    missing_fields = draft.get("missing_fields", [])
    if "vendor" in missing_fields or "quote" in missing_fields:
        raise ValueError("Procurement request requires vendor and quote before confirmation")

    approval_chain = payload.get("approval_chain", [])
    return {
        "request_type": "procurement",
        "status": "submitted_for_approval",
        "request_id": _build_request_id(draft),
        "item_name": draft.get("item_name"),
        "estimated_amount": draft.get("estimated_amount"),
        "approval_chain": approval_chain,
    }


def _build_request_id(draft: dict[str, object]) -> str:
    item_name = str(draft.get("item_name") or "procurement")
    normalized = item_name.lower().replace(" ", "-")
    amount = draft.get("estimated_amount") or "unknown"
    return f"proc-{normalized}-{amount}"
```

- [ ] **Step 4: Execute procurement action through current action service**

Modify `apps/api/app/services/action_service.py` imports:

```python
from app.services.procurement_service import build_procurement_request_result
```

Add this branch to `_execute_action` before the final unsupported-action error:

```python
if action["action_type"] == "create_procurement_request":
    return build_procurement_request_result(payload)
```

- [ ] **Step 5: Verify lifecycle tests and existing action tests pass**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests/test_procurement_action_lifecycle.py app/tests/test_action_lifecycle.py app/tests/test_action_persistence.py -v
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/ruff check app
```

Expected: selected lifecycle tests pass and ruff reports `All checks passed!`.

- [ ] **Step 6: Commit procurement action lifecycle**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/services/procurement_service.py apps/api/app/services/action_service.py apps/api/app/tests/test_procurement_action_lifecycle.py
git commit -m "feat: add procurement action safety"
```

---

### Task 6: Procurement Eval Cases

**Files:**
- Modify: `evals/run_eval.py`
- Modify: `evals/cases/office_agent_cases.jsonl`
- Test: `evals/test_run_eval.py`

- [ ] **Step 1: Write failing eval runner unit test**

Modify `evals/test_run_eval.py` by adding:

```python
from evals.run_eval import evaluate_workflow_expectations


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
```

- [ ] **Step 2: Run eval unit test to verify RED**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2
apps/api/.venv/bin/pytest evals/test_run_eval.py -v
```

Expected: FAIL because `evaluate_workflow_expectations` does not exist.

- [ ] **Step 3: Extend eval runner for workflow cases**

Modify `evals/run_eval.py`:

```python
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
        "workflow_ok": workflow_result["ok"],
        "lifecycle_status": lifecycle_result["status"],
        "workflow_type": workflow_result["workflow_type"],
        "actual_actions": action_types,
    }
```

Add:

```python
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
```

Modify the `passed` calculation in `main()`:

```python
passed = sum(
    1
    for result in results
    if result["citation_ok"]
    and result["actions_ok"]
    and result["document_ok"]
    and result["lifecycle_ok"]
    and result["workflow_ok"]
)
```

- [ ] **Step 4: Add procurement eval case**

Append to `evals/cases/office_agent_cases.jsonl`:

```json
{"id":"procurement-high-it-001","api_path":"/workflows/analyze","input":"我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。","expected_citation":true,"expected_actions":["create_procurement_request"],"expected_workflow_type":"procurement_request","expected_approval_roles":["department_manager","finance_reviewer","procurement_reviewer","general_manager"],"expected_compliance_rule_ids":["procurement.amount_threshold","procurement.it_equipment_review","procurement.missing_materials"]}
```

- [ ] **Step 5: Verify eval unit test passes**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2
apps/api/.venv/bin/pytest evals/test_run_eval.py -v
```

Expected: eval unit tests pass.

- [ ] **Step 6: Commit procurement eval support**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add evals/run_eval.py evals/test_run_eval.py evals/cases/office_agent_cases.jsonl
git commit -m "test: evaluate procurement workflows"
```

---

### Task 7: Documentation And Full Verification

**Files:**
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Modify: `docs/demo-script.md`
- Modify: `docs/evaluation.md`

- [ ] **Step 1: Update README current capabilities**

Modify `README.md` capabilities list to include:

```markdown
- Procurement workflow analysis with extracted fields, compliance checks, approval chain, and confirmable action proposal
- Finance/procurement policy retrieval with structured citations
```

Add a procurement demo request under `## Demo Requests`:

````markdown
Procurement compliance:

```text
我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。
```

Expected behavior: identify a procurement workflow, extract item/quantity/amount/department/purpose,
cite procurement and budget policy, flag missing vendor/quote materials, generate department manager,
finance, procurement, and general manager approval steps, and propose a `create_procurement_request`
action that requires confirmation.
````

- [ ] **Step 2: Update architecture and demo docs**

In `docs/architecture.md`, add a `## Procurement Workflow Backbone` section:

```markdown
## Procurement Workflow Backbone

Phase 4 adds `/workflows/analyze` for finance/procurement workflow analysis.
The workflow service classifies procurement intent, extracts a structured
request draft, retrieves procurement policy with LlamaIndex, runs deterministic
compliance rules, plans an approval chain, registers a proposed procurement
action, and emits an audit trace.

Policy retrieval provides evidence; deterministic compliance rules make the
pass/warning/block decisions. This split keeps the Agent explainable and avoids
outsourcing spending-control correctness to generated text.
```

In `docs/demo-script.md`, add a procurement demo section with the request and the
expected fields, risk flags, approval chain, action proposal, and trace.

In `docs/evaluation.md`, document the new procurement eval case:

```markdown
- `procurement-high-it-001`: calls `/workflows/analyze`, expects a procurement
  workflow, procurement action proposal, policy citation, amount threshold rule,
  IT equipment review rule, missing materials rule, and the department manager,
  finance, procurement, and general manager approval roles.
```

- [ ] **Step 3: Run full backend verification**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests -v
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/ruff check app
```

Expected: all backend tests pass and ruff reports `All checks passed!`.

- [ ] **Step 4: Run frontend verification**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/web
npm run lint
npm run build
```

Expected: frontend lint and production build pass. Phase 4 does not require frontend UI changes.

- [ ] **Step 5: Run eval unit and HTTP eval**

Start or restart the backend on port 8001:

```bash
screen -S zhi-neng-v2-api -X quit || true
pkill -f '/Users/lei/cursor/zhi_neng_v2/apps/api/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001' || true
screen -dmS zhi-neng-v2-api bash -lc 'cd /Users/lei/cursor/zhi_neng_v2/apps/api && exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001 > /tmp/zhi_neng_v2_api.log 2>&1'
```

Verify health and eval:

```bash
curl -sS http://127.0.0.1:8001/health
cd /Users/lei/cursor/zhi_neng_v2
apps/api/.venv/bin/pytest evals/test_run_eval.py -v
apps/api/.venv/bin/python evals/run_eval.py
```

Expected:

- health returns `{"status":"ok","service":"enterprise-office-agent-api"}`
- eval unit tests pass
- eval runner reports all cases passed, including `procurement-high-it-001`

- [ ] **Step 6: Clean generated test database**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2
rm -f apps/api/test_office_agent.db apps/api/test_office_agent.db-shm apps/api/test_office_agent.db-wal
```

- [ ] **Step 7: Commit docs and verification updates**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add README.md docs/architecture.md docs/demo-script.md docs/evaluation.md
git commit -m "docs: document procurement workflow phase"
```

- [ ] **Step 8: Push Phase 4 branch**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git status --short --branch
git push origin feature/v2-finance-procurement-agent
```

Expected: working tree is clean before push, and remote branch receives the Phase 4 commits.

---

## Completion Note

Completed on 2026-07-19 as the Phase 4 procurement workflow backbone, with a final hardening pass for:

- Procurement consultation/action boundary: concrete policy questions such as “我想了解采购 3 台电脑需要哪些审批？” are rejected by `/workflows/analyze` without action/audit side effects unless the user uses explicit execution intent.
- Procurement confirmation safety: `create_procurement_request` confirmation now requires core draft fields plus vendor and quote before execution.
- Compliance honesty: `procurement.self_approval_block` is a warning until approver identity resolution or manual independent-approver review verifies the applicant is not the sole approver.
- Repeatable demos/evals: action IDs skip persisted collisions after service restart, so repeated HTTP eval/demo runs do not hit the `agentaction.action_id` unique constraint.
- Demo accuracy: procurement is documented as an API workflow demo in this phase; frontend procurement UI remains a later phase.

Final verification commands run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests -v
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/ruff check app

cd /Users/lei/cursor/zhi_neng_v2
apps/api/.venv/bin/pytest evals/test_run_eval.py -v
apps/api/.venv/bin/ruff check evals
apps/api/.venv/bin/python evals/run_eval.py

cd /Users/lei/cursor/zhi_neng_v2/apps/web
npm run lint
npm run build
```

Results: backend tests `93 passed, 1 warning`; backend lint passed; eval tests `7 passed`; eval lint passed; HTTP eval `5/5`; frontend lint/build passed.

---

## Self-Review Checklist

- Spec coverage:
  - Structured procurement extraction: Task 1.
  - Policy-backed analysis with LlamaIndex boundary: Task 3 and Task 4.
  - Deterministic compliance checks: Task 2.
  - Approval-chain planning: Task 2 and Task 4.
  - Confirmable procurement action proposal: Task 4 and Task 5.
  - Confirmation-time missing-material guard: Task 5.
  - Trace/audit output: Task 4.
  - Eval coverage: Task 6.
  - Portfolio docs: Task 7.
- Scope boundary:
  - Phase 4 does not build the frontend finance workspace.
  - Phase 4 does not refactor actions into the Tool Registry.
  - Phase 4 does not persist workflow instances beyond existing action/audit persistence.
  - These are reserved for Phase 5 through Phase 7 from the v2.0 design.
- Type consistency:
  - `WorkflowType.PROCUREMENT_REQUEST` serializes to `procurement_request`.
  - `ApprovalRole.GENERAL_MANAGER` serializes to `general_manager`.
  - `create_procurement_request` is added to `AgentActionType` before action registration is used.
  - `WorkflowAnalysisResult.proposed_actions` uses the existing action response shape.
