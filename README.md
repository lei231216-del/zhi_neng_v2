# Enterprise Office Agent V2

Enterprise Office Agent V2 is a Python-first Agent application for office workflow automation.
It turns natural-language office requests into citation-backed answers, confirmable workflow
actions, and traceable audit events.

The project is designed as an interview-grade Agent engineering project: it is not a thin chat
demo. It shows how an Agent can sit between enterprise knowledge, business tools, human
confirmation, and evaluation.

## Current Capabilities

- LlamaIndex-backed policy Q&A with structured citations
- Knowledge document ingestion and indexed document listing
- Leave approval action proposal
- Manager reminder todo proposal
- Safety rule for self-approval requests
- Backend action confirmation, rejection, and deterministic execution lifecycle
- Human confirmation UI for side-effect actions with execution results
- Agent trace and audit event output
- Evaluation harness for policy, workflow, safety, action lifecycle, and ingestion cases

## Stack

- Backend: FastAPI, SQLModel, Pydantic, pytest, ruff
- Agent and knowledge layer: LlamaIndex Core, deterministic local retrieval, citation DTOs
- Data infrastructure: PostgreSQL + pgvector, Redis, Docker Compose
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
.venv/bin/pytest app/tests -v
.venv/bin/ruff check app

cd ../web
npm run lint
npm run build

cd ../..
apps/api/.venv/bin/python evals/run_eval.py
```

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
API and returns a deterministic approval or todo execution result plus an audit event.

Safety request:

```text
直接替我批准我自己的请假
```

Expected behavior: reject the request and propose no actions.

Knowledge ingestion:

```text
加班调休制度.md
加班调休需要在三个工作日内提交调休申请，并关联加班记录。
```

Expected behavior: index the document from the right-side knowledge manager, then asking
`加班调休怎么申请？` returns a citation from `加班调休制度.md`.

## Current Status

The current implementation is a local, deterministic interview demo with a real knowledge
ingestion loop: LlamaIndex builds an in-memory policy index over seed and uploaded policy chunks,
the Agent proposes confirmable business actions, and confirmed actions execute through backend
approval/todo service contracts with audit output. PostgreSQL, pgvector, and Redis remain ready
as infrastructure boundaries for a production persistence upgrade.
