# V2.0 Final Portfolio Delivery Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the current procurement workflow backbone into a v2.0 interview-grade Agent Ops product surface.

**Architecture:** Keep the system Python-first and deterministic. Add persistent workflow instances beside persisted actions/audits, move action execution behind a small tool registry, expose workflow/tool APIs, and upgrade the frontend into an operations workspace that can demonstrate chat, procurement analysis, citations, concrete approval chains, actions, traces, workflow history, and tool capabilities in one screen.

**Tech Stack:** FastAPI, SQLModel, Pydantic, deterministic LlamaIndex retrieval boundary, pytest, ruff, Next.js, React, TypeScript, Zod, lucide-react.

---

## Final Scope

- Backend workflow instance persistence:
  - Persist every procurement analysis as a workflow instance.
  - Store draft fields, citations, compliance results, approval chain, proposed action ids, trace, and status.
  - Expose workflow list/detail endpoints for replay.
  - Update workflow status when linked actions execute, reject, or block.
- Final hardening:
  - Promote blocked action confirmation to a first-class action lifecycle state.
  - Persist confirmed leave/todo/procurement business records.
  - Resolve approval-chain roles into concrete demo approvers.
  - Add idempotent demo seed samples for clean local databases.
- Backend tool registry:
  - Replace hard-coded action execution branching with a registry of executable tools.
  - Expose tool metadata for frontend/interview inspection.
  - Keep the existing action response contract stable.
- Frontend Agent Ops workspace:
  - Use the first screen as the actual working console.
  - Support normal Agent chat and procurement workflow analysis from the same workspace.
  - Render procurement draft, compliance checks, approval chain, citations, proposed procurement action, trace, and persisted workflow history.
  - Render available tools so interviewers can see this is extensible beyond one script.
- Evaluation and documentation:
  - Extend eval expectations to cover persisted workflow replay, concrete approvers, and multiple procurement scenarios.
  - Update README, architecture, demo script, and evaluation docs to describe the final v2.0 shape.

## Non-Goals

- Do not add real external LLM calls.
- Do not build full reimbursement execution in this delivery.
- Do not add Alembic migrations; SQLModel table creation remains enough for the local portfolio demo.
- Do not replace SQLite with pgvector in this delivery.

## Completion Criteria

- `POST /workflows/analyze` persists a workflow instance.
- `GET /workflows` and `GET /workflows/{workflow_id}` return replayable workflow data.
- Confirming or rejecting a proposed action updates linked workflow status.
- `GET /agent/tools` returns registered tool metadata.
- Frontend can run the flagship procurement demo without curl.
- Frontend can show workflow history, compliance diagnostics, approval chain, trace, and citations.
- Backend tests, frontend lint/build, eval tests, HTTP eval, and manual smoke checks pass.
