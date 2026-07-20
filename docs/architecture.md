# Architecture

V2 is an Agent-driven enterprise office workflow system. Its center of gravity is not a chat UI,
but a controlled workflow loop:

```text
User message
  -> FastAPI /agent/message
  -> Policy retrieval with citations from seed or ingested documents
  -> Intent and safety checks
  -> Confirmable action proposals
  -> Human decision in the frontend
  -> Backend action confirmation or rejection
  -> Todo / Approval / ProcurementRequest execution path
  -> SQLModel action/audit/workflow/business persistence
  -> Trace inspection and evaluation
```

## Backend Boundary

FastAPI owns the product-facing API surface:

- `/auth/demo-login` for demo identity
- `/organization/snapshot` for seed users and departments
- `/knowledge/query` for citation-backed policy answers
- `/knowledge/documents` for text policy ingestion and indexed document listing
- `/agent/message` for Agent orchestration
- `/agent/tools` for registered tool metadata
- `/demo/seed` for idempotent local demo workflow samples
- `/workflows/analyze` for finance/procurement workflow analysis
- `/workflows` and `/workflows/{workflow_id}` for workflow replay
- `/agent/actions/{action_id}/confirm` for executing a proposed side-effect action
- `/agent/actions/{action_id}/reject` for rejecting a proposed side-effect action
- `/todos` and `/approvals/leave` for persisted business action execution contracts
- `/audit/sessions/{session_id}/events` for trace inspection

The backend keeps business services deterministic and testable. The Agent layer does not directly
mutate business state inside `/agent/message`; it registers proposed actions that require a
separate confirmation call. Action records, audit events, and current-run knowledge document
metadata are persisted through SQLModel repositories. Confirmed business actions create real
demo-domain rows for approvals, todos, and procurement requests instead of returning frontend-only
state.
Business safety gates are also part of the lifecycle contract: when a proposed action cannot be
confirmed safely, the confirmation API returns a persisted `blocked` action with an
`action_blocked` audit event instead of treating the gate as an unmodeled frontend error.

## Agent Flow

`AgentService` separates three concerns:

1. Safety: unsafe self-approval requests are rejected before retrieval or action proposal.
2. Knowledge: policy answers are returned with citations.
3. Workflow: leave-related requests with execution intent produce confirmable actions.
4. Lifecycle: confirmed actions execute through business services; rejected actions produce no
   business result.

This distinction matters because a policy question such as `病假怎么申请？` should not create a
leave approval, while `帮我发起审批并提醒主管` should.

## Knowledge Layer

The RAG service exposes a stable citation contract:

```text
question -> answer + citations[]
```

Under the hood, `KnowledgeBaseService` owns seed documents, current-run ingested text documents,
document metadata, and LlamaIndex rebuilds. The local implementation builds a LlamaIndex
`VectorStoreIndex` from employee handbook chunks plus uploaded policy chunks stored in SQLModel
during the active demo run. On service startup the local knowledge base resets to seed documents
to keep demos deterministic; long-lived cross-restart retrieval persistence is intentionally left
to the pgvector upgrade path. It uses deterministic local embedding and LLM stubs so tests and
demos do not depend on external model calls. A light lexical rerank keeps Chinese policy-section
selection stable for interview demos while preserving the LlamaIndex retrieval boundary.

The current default database is SQLite for local reliability. PostgreSQL is available through
`DATABASE_URL`. The next production upgrade path is to replace the local in-memory LlamaIndex
retrieval index with pgvector persistence and real embedding models while keeping the API shape,
citation DTOs, tests, frontend rendering, and eval checks.

## Procurement Workflow System

V2.0 adds `/workflows/analyze` for finance/procurement workflow analysis.
The workflow service classifies procurement intent, extracts a structured
request draft, retrieves procurement policy with LlamaIndex, runs deterministic
compliance rules, plans a concrete approver chain, registers a proposed procurement
action, persists a workflow instance, and emits an audit trace.

Policy retrieval provides evidence; deterministic compliance rules make the
pass/warning/block decisions. This split keeps the Agent explainable and avoids
outsourcing spending-control correctness to generated text.

Workflow instances persist the replay surface for interviews and debugging:

- structured draft fields
- policy answer and citations
- compliance diagnostics
- approval chain with approver ids and names
- proposed action ids
- trace steps
- status: `awaiting_confirmation`, `executed`, `rejected`, or `blocked`

When a linked action is confirmed, rejected, or blocked by a safety gate, the workflow status is
updated through the same backend lifecycle path. Procurement confirmation revalidates core fields,
vendor/quote materials, required approval roles, exact concrete approver identity from the demo
approver resolver, and independent non-requester approvers before creating a `ProcurementRequest`
row.

## Tool Registry

Side-effect action execution is routed through a small tool registry. The registry exposes
metadata for `create_leave_approval`, `create_todo`, and `create_procurement_request`, including
required fields, confirmation requirements, and risk level. This keeps the action lifecycle
extensible without hiding business execution behind generated text.

## Action Lifecycle

Actions are persisted through the SQLModel action repository with fields that matter for
safety:

- `action_id`: stable id generated when the Agent proposes the action
- `status`: `proposed`, `executed`, `rejected`, or `blocked`
- `execution_result`: deterministic business result after confirmation, or blocked reason
- `audit_event`: execution, rejection, or blocked event for traceability

This models a production pattern: the Agent proposes structured intent, but a separate explicit
human decision is required before side effects happen.
Blocked confirmation is a first-class state: the action is persisted as `blocked`, the linked
workflow replays as `blocked`, and the response includes the blocked reason plus `action_blocked`
audit metadata.

## Audit Persistence

`build_audit_event` persists events by default. The audit route returns stored events for a session,
with a demo fallback only when no events exist. This makes `agent_trace`, `action_executed`,
`action_rejected`, and `action_blocked` inspectable after the original Agent response.

## Frontend Boundary

The Next.js frontend is an Agent workspace, not a landing page. It displays:

- Agent and procurement workflow run modes
- User request presets for policy, leave workflow, safety, and procurement
- Knowledge manager for text policy ingestion and indexed document listing
- Agent reply
- Procurement draft fields, compliance checks, approval chain, and workflow history
- One-click demo seed for stable local workflow samples
- Visible blocked-state feedback when a safety gate prevents confirmation
- Concrete approver names and ids inside the procurement approval chain
- Registered tool metadata
- Citation cards
- Proposed action cards that call backend confirm/reject APIs
- Execution result and action audit summaries
- Trace steps
- Audit events

The frontend calls its own Next.js API proxies for Agent messages, workflow analysis, workflow
history, action lifecycle, audit events, tool metadata, demo seed, and knowledge documents. This
keeps browser calls simple and avoids CORS friction during local demos.

## Evaluation

The evaluation harness checks current system promises:

- Policy questions return citations and no actions.
- Workflow requests return citations and the expected action types.
- Confirming a workflow action returns `executed`, an execution result, and an `action_executed`
  audit event.
- Confirming an unsafe or incomplete procurement action returns `blocked`, a blocked reason, an
  `action_blocked` audit event, and a replayed workflow with `blocked` status.
- Procurement workflow analysis returns extracted fields, policy citations, compliance
  diagnostics, concrete approver roles and identities, a persisted workflow replay, and a
  confirmable procurement action proposal.
- The eval runner exits non-zero when any case fails, so the JSONL suite works as a regression
  gate rather than a passive report.
- Unsafe requests return no citations and no actions.
- Ingested documents become queryable and return the expected citation document.

These cases are small, but they are valuable because they guard the Agent boundary between
answering, proposing, and refusing.

## Why Human Confirmation

Creating todos and approvals changes business state. V2 treats these as side-effect actions and
requires explicit human confirmation before execution. This is the most important architectural
choice in the current version: the Agent can propose, explain, and trace, but it should not silently
perform sensitive office operations.
