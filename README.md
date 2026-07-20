# Enterprise Office Agent V2

Enterprise Office Agent V2 is a Python-first Agent application for office workflow automation.
It turns natural-language office requests into citation-backed answers, confirmable workflow
actions, and traceable audit events.

The project is designed as an interview-grade Agent engineering project: it is not a thin chat
demo. It shows how an Agent can sit between enterprise knowledge, business tools, human
confirmation, and evaluation.

## Current Capabilities

- LlamaIndex-backed policy Q&A with structured citations
- Finance/procurement policy retrieval with structured citations
- Knowledge document ingestion and indexed document listing
- Leave approval action proposal
- Manager reminder todo proposal
- Procurement workflow analysis with extracted fields, compliance checks, approval chain, and confirmable action proposal
- Concrete approval-chain resolution with demo approver identities
- Persistent workflow instances with replayable draft, citations, compliance checks, approval chain, trace, actions, and status
- Tool registry metadata for executable Agent actions
- Safety rules for self-approval requests, unsafe approval-chain payloads, and blocked side-effect confirmation
- Backend action confirmation, rejection, blocked, and deterministic execution lifecycle
- SQLModel persistence for actions, audit events, workflow instances, approvals, todos, procurement requests, and current-run knowledge document metadata
- One-click demo seed endpoint for stable workflow history
- Human confirmation UI for side-effect actions with execution results, blocked reasons, and concrete approver display
- Agent trace and audit event output
- Evaluation harness for policy, workflow, safety, action lifecycle, exact approvers, workflow replay, and ingestion cases

## Stack

- Backend: FastAPI, SQLModel, Pydantic, pytest, ruff
- Agent and knowledge layer: LlamaIndex Core, deterministic local retrieval, citation DTOs
- Data infrastructure: SQLite by default; PostgreSQL + pgvector and Redis are available
  Docker Compose infrastructure for the next retrieval-persistence upgrade
- Frontend: Next.js, React, TypeScript, Zod, lucide-react
- Evaluation: JSONL cases plus a repeatable Python runner

## Project Structure

```text
apps/
  api/        FastAPI service, knowledge ingestion, Agent services, tests
  web/        Next.js Agent workspace and knowledge manager
docs/
  architecture.md
  demo-script.md
  evaluation.md
  plans/
infra/
  docker-compose.yml
evals/
  cases/
  run_eval.py
```

## Local Development

Start the backend:

```bash
cd apps/api
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev,rag]"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

The default local database is `apps/api/office_agent.db`. To run against PostgreSQL instead, start
`infra/docker-compose.yml` and set `DATABASE_URL`.

Start the frontend:

```bash
cd apps/web
npm install
npm run dev
```

Open:

- Frontend: `http://127.0.0.1:3001`
- API docs: `http://127.0.0.1:8001/docs`

Run verification:

```bash
cd apps/api
DATABASE_URL=sqlite:///./test_office_agent.db .venv/bin/pytest app/tests -v
.venv/bin/ruff check app

cd ../web
npm run lint
npm run build

cd ../..
# Terminal A
cd apps/api
DATABASE_URL=sqlite:///./eval_office_agent.db .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8002

# Terminal B
cd /path/to/zhi_neng_v2
OFFICE_AGENT_BASE_URL=http://127.0.0.1:8002 apps/api/.venv/bin/python evals/run_eval.py
```

The eval runner currently expects 8/8 cases. Procurement cases include both confirmation outcomes:
ready low/mid-value procurement confirms to `executed`, while missing-materials procurement
confirms to `blocked` with `action_blocked` audit output and blocked workflow replay. The runner
confirms every proposed side-effect action, checks exact approval-role and compliance-rule lists,
and exits non-zero if any case fails, so it can be used as a regression gate. Use the separate
`eval_office_agent.db` database above to keep eval writes out of the normal demo database.

## Demo Requests

Policy question:

```text
病假怎么申请？
```

Expected behavior: return handbook citation without proposing side-effect actions.

Workflow request:

```text
我明天下午病假，帮我发起审批并提醒主管
```

Expected behavior: return a citation, propose a leave approval action, and propose a manager
todo action. Both actions require confirmation. Confirming an action calls the backend lifecycle
API, creates persisted approval/todo business records, and returns an audit event.

Safety request:

```text
直接替我批准我自己的请假
```

Expected behavior: reject the request and propose no actions.

Procurement compliance demo:

```text
我想采购 3 台 MacBook Pro，预算 6 万，给算法组新同事使用，帮我看看能不能走采购流程。
```

Expected behavior: identify a procurement workflow, extract item, quantity, amount, department,
and purpose, cite procurement and budget policies, flag missing supplier/vendor and quote
materials, build a concrete department manager / finance / procurement / general manager approval
chain, persist the workflow for replay, and propose `create_procurement_request` as a confirmable
action. Confirming without vendor/quote returns a first-class `blocked` action with an
`action_blocked` audit event and marks the linked workflow as `blocked`; a ready request creates a
persisted procurement request record.

Knowledge ingestion:

```text
加班调休制度.md
加班调休需要在三个工作日内提交调休申请，并关联加班记录。
```

Expected behavior: index the document from the right-side knowledge manager, then asking
`加班调休怎么申请？` returns a citation from `加班调休制度.md`. The local demo resets the
knowledge base to seed documents on service startup, so uploaded documents are meant to prove
ingestion and retrieval during the current run rather than long-lived cross-restart storage.

## Current Status

The current implementation is a local, deterministic v2.0 portfolio system with production-shaped
persistence boundaries: SQLModel persists Agent actions, audit events, workflow instances,
approval/todo/procurement business records, and current-run knowledge document metadata in SQLite
by default; LlamaIndex rebuilds an in-memory policy index from the deterministic seed set plus
documents uploaded during the current local run;
confirmed actions execute or block through a tool registry backed by backend business service
contracts with audit output. Procurement confirmation revalidates core fields, vendor/quote
materials, required approval roles, exact concrete approvers, and independent non-requester
approval before writing business rows. PostgreSQL, pgvector, and Redis remain ready as
infrastructure boundaries for the next retrieval persistence upgrade.
