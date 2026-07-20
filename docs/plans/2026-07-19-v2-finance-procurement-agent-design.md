# V2.0 Finance And Procurement Compliance Agent Design

Historical note: this was the initial V2.0 direction document. The implemented final portfolio
scope is superseded by `docs/plans/2026-07-19-v2-final-portfolio-delivery.md`, which intentionally
keeps reimbursement as a later extension and makes procurement the complete flagship workflow.

## Positioning

Enterprise Office Agent V2.0 upgrades the current office workflow demo into a
finance and procurement compliance Agent platform prototype.

The product is not a general chatbot. It focuses on one high-value enterprise
problem: helping employees create reimbursement or procurement requests while
the Agent extracts structured fields, retrieves policy evidence, checks rules,
proposes an approval chain, requests human confirmation before side effects, and
records an auditable decision trace.

The flagship interview scenario is procurement compliance:

```text
我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。
```

Expected behavior:

- Identify the request as a procurement workflow.
- Extract item, quantity, amount, department, business purpose, applicant, and
  missing fields.
- Retrieve procurement, budget, and approval policies with citations.
- Run deterministic compliance checks for amount threshold, budget category,
  required approvers, and missing materials.
- Produce a risk summary and approval chain.
- Propose a confirmable procurement action instead of executing silently.
- Persist workflow state, actions, policy evidence, and audit events.
- Allow the frontend to replay what the Agent did and why.

## Why This Direction

Finance and procurement are stronger than generic office automation because they
combine business value, structured workflow, policy complexity, permission
control, and audit requirements. This lets the project demonstrate Agent
engineering judgment instead of only prompt engineering.

Compared with the current leave-request demo, this direction adds stronger
interview signal:

- Higher business value: spending, budget, procurement, and reimbursement are
  core enterprise controls.
- Stronger Agent fit: the Agent must combine extraction, retrieval, rule checks,
  workflow planning, and human confirmation.
- Better evaluation surface: correctness can be tested with expected approvals,
  risk flags, citations, and action safety.
- Clearer production boundary: policy evidence and deterministic rules can be
  separated, tested, and audited.

## Product Promises

V2.0 should prove five system promises.

1. The Agent can turn unstructured finance/procurement requests into structured
   workflow intent.
2. The Agent cites enterprise policy before giving compliance advice.
3. The Agent does not execute spending-related side effects without human
   confirmation.
4. The system can explain and replay each decision step.
5. The evaluation suite can detect wrong citations, missing risk flags, unsafe
   execution, and incorrect approval chains.

## User Roles

- Employee: submits a reimbursement or procurement request in natural language.
- Department manager: reviews business necessity and department budget fit.
- Finance reviewer: checks budget, invoice, reimbursement, and payment rules.
- Procurement reviewer: checks vendor, quote, amount threshold, and procurement
  process requirements.
- Admin/interviewer: inspects workflow templates, tool registry, traces, and
  evaluation results.

The local demo can keep demo identities deterministic. The design should still
model role-based permission boundaries so the project can be explained as a
production-shaped system.

## Core Workflows

### Procurement Compliance Workflow

Input example:

```text
我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。
```

Agent steps:

1. Classify intent as `procurement_request`.
2. Extract a draft request:
   - item name: `MacBook Pro`
   - quantity: `3`
   - estimated amount: `60000`
   - department: `算法组`
   - purpose: `新同事办公设备`
3. Retrieve relevant policies:
   - procurement threshold policy
   - budget approval policy
   - IT equipment purchase policy
4. Run compliance checks:
   - amount above department-manager-only threshold
   - IT equipment category requires procurement review
   - quote/vendor/material fields are missing
   - finance review is required before final approval
5. Generate approval chain:
   - department manager
   - finance reviewer
   - procurement reviewer
   - general manager if amount exceeds configured threshold
6. Propose `create_procurement_request` as a confirmable action.
7. Persist workflow, trace, policy evidence, action, and audit events.

### Reimbursement Compliance Workflow

Input example:

```text
我上周去北京见客户，机票 1800，酒店 2200，餐饮 780，帮我看看报销有没有问题。
```

Agent steps:

1. Classify intent as `reimbursement_request`.
2. Extract travel category, expense items, amount, date range, purpose, and
   missing invoice fields.
3. Retrieve reimbursement and travel policies.
4. Run checks for per-day meal cap, lodging cap, missing invoice, and approval
   requirements.
5. Produce risk flags and required supplements.
6. Propose `create_reimbursement_request` only after user confirmation.

The first implementation phase should focus on procurement. Reimbursement should
share the same workflow abstractions and can be added after the procurement path
proves the platform shape.

## Architecture

```text
User message
  -> Agent Orchestrator
  -> Intent Classifier
  -> Workflow Template Resolver
  -> Field Extractor
  -> Policy Retrieval with citations
  -> Compliance Rule Engine
  -> Approval Chain Planner
  -> Tool Registry
  -> Confirmable Action Proposal
  -> Human confirmation
  -> Business execution service
  -> Workflow/action/audit persistence
  -> Trace replay and eval reporting
```

### Agent Orchestrator

The orchestrator coordinates the flow and owns the trace. It should not contain
all business logic. Its job is to call small units in order, collect their
outputs, and produce a structured response.

Responsibilities:

- route message to a workflow type
- call extraction, retrieval, rule checks, and approval planning
- propose safe actions
- persist trace steps and audit events

### Workflow Template Resolver

Workflow templates make the project feel like a platform rather than one hard
coded procurement script.

Initial templates:

- `procurement_request`
- `reimbursement_request`

Each template defines:

- required fields
- optional fields
- relevant policy tags
- compliance check ids
- allowed action types
- approval chain strategy

### Field Extractor

The extractor returns structured request drafts. In the local deterministic demo
it can use rule-based parsing for stable tests. The interface should allow a
future LLM extraction implementation.

Example `ProcurementRequestDraft`:

- `item_name`
- `quantity`
- `estimated_amount`
- `department`
- `business_purpose`
- `vendor`
- `requested_by`
- `missing_fields`

### Policy Retrieval

The project should continue using LlamaIndex. V2.0 should keep the current local
deterministic retrieval behavior for tests, but the interface should prepare for
PostgreSQL plus pgvector persistence.

Policy evidence must be separated from deterministic checks:

- RAG retrieves and cites relevant policy text.
- Rule engine makes deterministic pass/warn/block decisions.

This separation is important in interviews because it shows that the system does
not outsource compliance correctness entirely to the language model.

### Compliance Rule Engine

Rules are deterministic and testable. Each rule returns a structured result:

- `rule_id`
- `severity`: `pass`, `warning`, or `block`
- `message`
- `evidence`
- `required_fields`
- `suggested_next_step`

Initial procurement rules:

- `procurement.amount_threshold`
  - amount below 10000: department manager approval
  - amount from 10000 to 50000: department manager plus finance approval
  - amount above 50000: department manager, finance, procurement, and general
    manager approval
- `procurement.it_equipment_review`
  - IT equipment requires procurement review and asset registration.
- `procurement.missing_materials`
  - vendor, quote, and business purpose must be present before execution.
- `procurement.self_approval_block`
  - applicant cannot be the only approver of their own request.

Initial reimbursement rules:

- `reimbursement.invoice_required`
- `reimbursement.travel_amount_threshold`
- `reimbursement.meal_limit`
- `reimbursement.self_approval_block`

### Approval Chain Planner

The approval planner turns rule results into an ordered approval chain. It should
be deterministic and explainable.

Example output:

```json
[
  {"role": "department_manager", "reason": "Business necessity and department budget"},
  {"role": "finance_reviewer", "reason": "Amount exceeds finance review threshold"},
  {"role": "procurement_reviewer", "reason": "IT equipment purchase"},
  {"role": "general_manager", "reason": "Amount exceeds 50000"}
]
```

### Tool Registry

The current action lifecycle should evolve into a registry of tools. A tool
definition contains:

- `tool_name`
- `description`
- `input_schema`
- `requires_confirmation`
- `allowed_roles`
- `executor`

Initial tools:

- `create_procurement_request`
- `create_reimbursement_request`
- `create_approval_task`
- `request_missing_materials`
- `create_manager_todo`

The Agent proposes tool calls. The backend executes only after confirmation.

### Persistence

Existing persisted actions, audit events, and knowledge documents should remain.
V2.0 adds persistence for workflow concepts:

- workflow templates
- workflow instances
- extracted request drafts
- compliance check results
- approval chain steps
- policy evidence attached to a workflow
- tool call proposals and execution results

SQLite remains the default local demo database. PostgreSQL remains the target
production database through `DATABASE_URL`.

### Frontend Workspace

The frontend should stay an operational workspace, not a landing page.

V2.0 frontend areas:

- Chat/request panel
- Workflow summary panel
- Extracted fields panel with missing-field indicators
- Policy evidence panel
- Compliance result panel
- Approval chain panel
- Confirmable action cards
- Trace replay panel
- Evaluation status panel

The procurement demo should be usable from the first screen with presets and
manual input.

### Evaluation

The eval suite should add finance/procurement cases that verify:

- intent classification
- extracted fields
- required missing fields
- expected policy citation documents
- expected compliance severities
- expected approval chain roles
- no execution before confirmation
- persisted audit events after confirmation or rejection

Example cases:

- low amount procurement: department manager approval only
- high amount IT procurement: finance, procurement, and general manager required
- missing vendor and quote: warning during analysis, blocked during confirmation
  until the required materials are supplied
- self approval request: blocked, no executable action
- reimbursement missing invoice: warning and missing material request

## API Shape

The V2.0 implementation should use these endpoint names so the frontend, tests,
and demo script can share one stable contract.

Recommended additions:

- `POST /workflows/analyze`
  - input: `session_id`, `message`, optional `workflow_type`
  - output: workflow instance, extracted fields, citations, compliance results,
    approval chain, proposed actions, trace
- `GET /workflows/{workflow_id}`
  - output: persisted workflow state
- `GET /workflows/{workflow_id}/trace`
  - output: replayable trace events
- `POST /agent/actions/{action_id}/confirm`
  - keep current endpoint and extend execution for procurement/reimbursement
- `POST /agent/actions/{action_id}/reject`
  - keep current endpoint

The existing `/agent/message` route can remain as the chat-compatible entrypoint
and internally delegate to the workflow analyzer when the request is finance or
procurement related.

## Implementation Phases

### Phase 4: Procurement Workflow Backbone

Build the procurement request draft, deterministic rule engine, approval planner,
and workflow analysis API. The deliverable is a backend-first procurement flow
with tests and eval cases.

### Phase 5: Tool Registry And Confirmable Execution

Refactor current action execution into a tool registry. Add
`create_procurement_request` and keep leave/todo actions compatible. The
deliverable is a platform-shaped action boundary.

### Phase 6: Workflow Persistence And Trace Replay

Persist workflow instances, extracted drafts, compliance results, approval
chains, and policy evidence. Add trace replay endpoints. The deliverable is a
decision history that can be inspected after the original request.

### Phase 7: Frontend Finance Workspace

Upgrade the frontend into a finance/procurement workspace with extracted fields,
compliance checks, approval chain, citations, actions, and trace replay. The
deliverable is an interview-ready demo screen.

### Phase 8: Evaluation Center And Portfolio Packaging

Add procurement/reimbursement eval cases, an eval report view or static report,
and update README, architecture, and demo script. The deliverable is a portfolio
project that can be explained as an Agent engineering system.

## Out Of Scope For V2.0

- Real payment or ERP integration.
- Real company SSO.
- Real OCR for invoice images.
- Real legal or tax advice.
- Multi-tenant production deployment.
- Fine-tuned model training.

These can be mentioned as future extensions, but V2.0 should focus on a
complete, controlled, inspectable workflow rather than pretending to be an ERP.

## Interview Narrative

The strongest way to explain this project:

> 我做的不是一个通用聊天机器人，而是一个企业费用与采购流程 Agent 平台雏形。它把自然语言请求转成结构化流程，通过 LlamaIndex 检索制度依据，再用确定性规则做合规判断，最后生成需要人工确认的工具调用。系统会持久化 action、workflow 和 audit trace，所以每一步为什么这么判断、引用了哪条制度、触发了哪个审批链，都可以回放和评测。

This narrative highlights three capabilities:

- Agent engineering: planning, tools, workflow, human confirmation.
- Backend engineering: persistence, APIs, domain modeling, tests, evals.
- Business understanding: compliance, approvals, auditability, risk control.

## Success Criteria

V2.0 is ready as a long-term portfolio project when:

- A procurement request can complete the full analyze-confirm-audit loop.
- At least one reimbursement path reuses the same workflow abstractions.
- Tool calls are registered through a Tool Registry instead of being scattered
  through hard-coded service branches.
- Compliance checks are deterministic and covered by tests.
- Policy answers include citations and do not replace rule checks.
- The frontend shows extracted fields, risk flags, approval chain, citations,
  confirmable actions, and trace replay.
- Eval cases cover safe, unsafe, low-risk, high-risk, missing-material, and
  confirmation lifecycle scenarios.
- README and demo script explain the project as an enterprise process Agent
  platform prototype.
