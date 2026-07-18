# Architecture

V2 is an Agent-driven enterprise office workflow system. Its center of gravity is not a chat UI,
but a controlled workflow loop:

```text
User message
  -> FastAPI /agent/message
  -> Policy retrieval with citations
  -> Intent and safety checks
  -> Confirmable action proposals
  -> Human decision in the frontend
  -> Todo / Approval execution path
  -> Trace, audit, and evaluation
```

## Backend Boundary

FastAPI owns the product-facing API surface:

- `/auth/demo-login` for demo identity
- `/organization/snapshot` for seed users and departments
- `/knowledge/query` for citation-backed policy answers
- `/agent/message` for Agent orchestration
- `/todos` and `/approvals/leave` for business action execution contracts
- `/audit/sessions/{session_id}/events` for trace inspection

The backend keeps business services deterministic and testable. The Agent layer does not directly
mutate business state; it proposes actions that require confirmation.

## Agent Flow

`AgentService` separates three concerns:

1. Safety: unsafe self-approval requests are rejected before retrieval or action proposal.
2. Knowledge: policy answers are returned with citations.
3. Workflow: leave-related requests with execution intent produce confirmable actions.

This distinction matters because a policy question such as `病假怎么申请？` should not create a
leave approval, while `帮我发起审批并提醒主管` should.

## Knowledge Layer

The current RAG service exposes a stable citation contract:

```text
question -> answer + citations[]
```

This is intentionally independent from the current retrieval implementation. The next milestone is
to replace the static policy response with LlamaIndex retrieval while keeping the same API shape,
tests, frontend rendering, and eval checks.

## Frontend Boundary

The Next.js frontend is an Agent workspace, not a landing page. It displays:

- User request presets
- Agent reply
- Citation cards
- Proposed action cards with local confirm/reject state
- Trace steps
- Audit events

The frontend calls its own `/api/agent/message` proxy, which forwards requests to the FastAPI
backend. This keeps browser calls simple and avoids CORS friction during local demos.

## Evaluation

The evaluation harness checks three early system promises:

- Policy questions return citations and no actions.
- Workflow requests return citations and the expected action types.
- Unsafe requests return no citations and no actions.

These cases are small, but they are valuable because they guard the Agent boundary between
answering, proposing, and refusing.

## Why Human Confirmation

Creating todos and approvals changes business state. V2 treats these as side-effect actions and
requires explicit human confirmation before execution. This is the most important architectural
choice in the current version: the Agent can propose, explain, and trace, but it should not silently
perform sensitive office operations.
