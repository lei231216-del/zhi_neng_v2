# Enterprise Office Agent V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `zhi_neng_v2`, a Python-first enterprise office workflow Agent that references the old AIWorkHelper business scope while using FastAPI, LlamaIndex, PostgreSQL/pgvector, Redis, and Next.js.

**Architecture:** The system is a business-heavy Agent application, not a thin RAG demo. FastAPI owns domain APIs, LlamaIndex owns document ingestion/retrieval/citations, the Agent layer turns user requests into auditable proposed actions, and Next.js displays chat, citations, pending confirmations, and execution traces.

**Tech Stack:** Python >=3.12, FastAPI, SQLModel/SQLAlchemy, Alembic, PostgreSQL + pgvector,
Redis, LlamaIndex, pytest, ruff, Next.js, React, TypeScript, Zod, lucide-react, Docker Compose.

**Implementation status on 2026-07-18:** the V2 interview demo has reached a runnable local
final form. It includes FastAPI domain APIs, deterministic LlamaIndex policy retrieval, proposed
Agent actions, backend confirm/reject lifecycle, Next.js confirmation UI, audit traces, and eval
coverage. The checkbox steps below are the original implementation instructions and are preserved
as planning history.

---

## Reference From Old Project

Use the old project as a product and business reference, not as code to copy directly:

- `MultiAgentWorkflowSystem/AIWorkHelper-Java`: user/org/todo/approval/chat/knowledge domain boundaries.
- `MultiAgentWorkflowSystem/AIWorkHelper-Java/src/main/java/com/aiwork/helper/ai/tools`: tool ideas for todo, approval, file, knowledge, chat summary.
- `MultiAgentWorkflowSystem/AIWorkHelper-Java/src/main/java/com/aiwork/helper/ai/agent`: main Agent + review Agent concept.
- `MultiAgentWorkflowSystem/aiworkhelper-web/src/views/chat/Index.vue`: visual ideas for review result, chat, group message summary, and AI execution progress.

V2 changes the center of gravity:

```text
Old: office system + AI assistant
V2: Agent-driven office workflow system
```

## Target File Structure

```text
/Users/lei/cursor/zhi_neng_v2/
  apps/
    api/
      pyproject.toml
      alembic.ini
      app/
        main.py
        core/
          config.py
          database.py
          security.py
        domain/
          users.py
          organization.py
          todos.py
          approvals.py
          documents.py
          agent.py
          audit.py
        repositories/
          users.py
          organization.py
          todos.py
          approvals.py
          documents.py
          audit.py
        services/
          auth_service.py
          organization_service.py
          todo_service.py
          approval_service.py
          document_service.py
          rag_service.py
          agent_service.py
          action_service.py
          audit_service.py
        routers/
          auth.py
          organization.py
          todos.py
          approvals.py
          documents.py
          agent.py
          audit.py
        tests/
          conftest.py
          test_auth.py
          test_todos.py
          test_approvals.py
          test_rag_service.py
          test_agent_actions.py
          test_audit.py
      migrations/
        versions/
    web/
      package.json
      next.config.ts
      src/
        app/
          layout.tsx
          page.tsx
          knowledge/page.tsx
          approvals/page.tsx
          todos/page.tsx
          audit/page.tsx
        components/
          agent-chat.tsx
          action-card.tsx
          citation-list.tsx
          trace-panel.tsx
        lib/
          api.ts
          types.ts
  infra/
    docker-compose.yml
    .env.example
  docs/
    architecture.md
    demo-script.md
    evaluation.md
  evals/
    cases/office_agent_cases.jsonl
    run_eval.py
```

---

### Task 1: Scaffold V2 Workspace

**Files:**
- Create: `/Users/lei/cursor/zhi_neng_v2/apps/api/pyproject.toml`
- Create: `/Users/lei/cursor/zhi_neng_v2/apps/api/app/main.py`
- Create: `/Users/lei/cursor/zhi_neng_v2/apps/api/app/core/config.py`
- Create: `/Users/lei/cursor/zhi_neng_v2/apps/api/app/tests/test_health.py`
- Create: `/Users/lei/cursor/zhi_neng_v2/infra/docker-compose.yml`
- Create: `/Users/lei/cursor/zhi_neng_v2/infra/.env.example`

- [ ] **Step 1: Create API package and failing health test**

Create `apps/api/app/tests/test_health.py`:

```python
from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok():
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "enterprise-office-agent-api"}
```

- [ ] **Step 2: Create project dependencies**

Create `apps/api/pyproject.toml`:

```toml
[project]
name = "enterprise-office-agent-api"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
  "fastapi>=0.116.0",
  "uvicorn[standard]>=0.30.0",
  "pydantic-settings>=2.4.0",
  "sqlmodel>=0.0.22",
  "psycopg[binary]>=3.2.0",
  "alembic>=1.13.2",
  "redis>=5.0.8",
  "python-jose[cryptography]>=3.3.0",
  "passlib[bcrypt]>=1.7.4",
  "python-multipart>=0.0.9",
]

[project.optional-dependencies]
rag = [
  "llama-index-core>=0.12.0",
  "llama-index-embeddings-openai>=0.3.0",
  "llama-index-vector-stores-postgres>=0.4.0",
]
dev = [
  "pytest>=8.3.0",
  "pytest-asyncio>=0.23.8",
  "httpx>=0.27.0",
  "ruff>=0.5.0",
]

[build-system]
requires = ["hatchling>=1.25"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["app"]

[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["app/tests"]

[tool.ruff]
line-length = 100
```

- [ ] **Step 3: Implement settings and health endpoint**

Create `apps/api/app/core/config.py`:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "enterprise-office-agent-api"
    database_url: str = "postgresql+psycopg://office_agent:office_agent@localhost:15432/office_agent"
    redis_url: str = "redis://localhost:16380/0"
    jwt_secret: str = "change-this-local-secret"
    llm_api_key: str = ""
    llm_model: str = "gpt-4.1-mini"
    embedding_model: str = "text-embedding-3-small"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
```

Create `apps/api/app/main.py`:

```python
from fastapi import FastAPI

from app.core.config import settings


app = FastAPI(title="Enterprise Office Agent API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
```

- [ ] **Step 4: Add local infrastructure**

Create `infra/docker-compose.yml`:

```yaml
name: zhi-neng-v2

services:
  postgres:
    image: pgvector/pgvector:pg16
    ports:
      - "15432:5432"
    environment:
      POSTGRES_USER: office_agent
      POSTGRES_PASSWORD: office_agent
      POSTGRES_DB: office_agent
    volumes:
      - zhi-neng-v2-postgres:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U office_agent -d office_agent"]
      interval: 5s
      timeout: 3s
      retries: 20

  redis:
    image: redis:7
    ports:
      - "16380:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 20

volumes:
  zhi-neng-v2-postgres:
```

Create `infra/.env.example`:

```env
DATABASE_URL=postgresql+psycopg://office_agent:office_agent@localhost:15432/office_agent
REDIS_URL=redis://localhost:16380/0
JWT_SECRET=replace-with-a-local-dev-secret
LLM_API_KEY=
LLM_MODEL=gpt-4.1-mini
EMBEDDING_MODEL=text-embedding-3-small
```

- [ ] **Step 5: Verify scaffold**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest app/tests/test_health.py -v
```

Expected:

```text
test_health_returns_ok PASSED
```

- [ ] **Step 6: Commit**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api infra
git commit -m "chore: scaffold enterprise office agent v2"
```

---

### Task 2: Domain Models And Database Session

**Files:**
- Create: `apps/api/app/core/database.py`
- Create: `apps/api/app/domain/users.py`
- Create: `apps/api/app/domain/organization.py`
- Create: `apps/api/app/domain/todos.py`
- Create: `apps/api/app/domain/approvals.py`
- Create: `apps/api/app/domain/documents.py`
- Create: `apps/api/app/domain/agent.py`
- Create: `apps/api/app/domain/audit.py`
- Create: `apps/api/app/tests/test_domain_models.py`

- [ ] **Step 1: Write model construction tests**

Create `apps/api/app/tests/test_domain_models.py`:

```python
from app.domain.agent import AgentAction, AgentActionStatus, AgentActionType
from app.domain.approvals import Approval, ApprovalStatus, ApprovalType
from app.domain.todos import Todo, TodoStatus


def test_todo_defaults_to_pending():
    todo = Todo(title="Prepare weekly report", description="Collect metrics", creator_id=1)
    assert todo.status == TodoStatus.PENDING


def test_leave_approval_defaults_to_waiting():
    approval = Approval(
        requester_id=1,
        approval_type=ApprovalType.LEAVE,
        title="Sick leave",
        reason="Fever",
    )
    assert approval.status == ApprovalStatus.WAITING


def test_agent_action_defaults_to_proposed():
    action = AgentAction(
        session_id="session-1",
        action_type=AgentActionType.CREATE_TODO,
        summary="Create todo for manager",
        payload={"title": "Review leave request"},
    )
    assert action.status == AgentActionStatus.PROPOSED
```

- [ ] **Step 2: Implement database session**

Create `apps/api/app/core/database.py`:

```python
from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from app.core.config import settings


engine = create_engine(settings.database_url, echo=False, pool_pre_ping=True)


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
```

- [ ] **Step 3: Implement domain models**

Create the domain files:

```python
# apps/api/app/domain/users.py
from datetime import datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel


class UserRole(StrEnum):
    ADMIN = "admin"
    MANAGER = "manager"
    EMPLOYEE = "employee"


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    display_name: str
    password_hash: str
    role: UserRole = UserRole.EMPLOYEE
    department_id: int | None = Field(default=None, foreign_key="department.id")
    manager_id: int | None = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

```python
# apps/api/app/domain/organization.py
from sqlmodel import Field, SQLModel


class Department(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    parent_id: int | None = Field(default=None, foreign_key="department.id")
    leader_id: int | None = Field(default=None, foreign_key="user.id")
```

```python
# apps/api/app/domain/todos.py
from datetime import datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel


class TodoStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class Todo(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    description: str
    creator_id: int = Field(foreign_key="user.id")
    assignee_id: int | None = Field(default=None, foreign_key="user.id")
    status: TodoStatus = TodoStatus.PENDING
    due_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

```python
# apps/api/app/domain/approvals.py
from datetime import datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel


class ApprovalType(StrEnum):
    LEAVE = "leave"
    PUNCH_CORRECTION = "punch_correction"
    GO_OUT = "go_out"


class ApprovalStatus(StrEnum):
    WAITING = "waiting"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELED = "canceled"


class Approval(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    requester_id: int = Field(foreign_key="user.id")
    approver_id: int | None = Field(default=None, foreign_key="user.id")
    approval_type: ApprovalType
    title: str
    reason: str
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: ApprovalStatus = ApprovalStatus.WAITING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

```python
# apps/api/app/domain/documents.py
from datetime import datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    INDEXED = "indexed"
    FAILED = "failed"


class KnowledgeDocument(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    filename: str
    storage_path: str
    status: DocumentStatus = DocumentStatus.UPLOADED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

```python
# apps/api/app/domain/agent.py
from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class AgentActionType(StrEnum):
    CREATE_TODO = "create_todo"
    CREATE_LEAVE_APPROVAL = "create_leave_approval"


class AgentActionStatus(StrEnum):
    PROPOSED = "proposed"
    CONFIRMED = "confirmed"
    EXECUTED = "executed"
    REJECTED = "rejected"
    FAILED = "failed"


class AgentAction(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(index=True)
    action_type: AgentActionType
    summary: str
    payload: dict = Field(sa_column=Column(JSONB))
    status: AgentActionStatus = AgentActionStatus.PROPOSED
    created_by: int | None = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

```python
# apps/api/app/domain/audit.py
from datetime import datetime, timezone

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class AuditEvent(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(index=True)
    event_type: str
    actor_id: int | None = Field(default=None, foreign_key="user.id")
    payload: dict = Field(sa_column=Column(JSONB))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

- [ ] **Step 4: Run model tests**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
pytest app/tests/test_domain_models.py -v
```

Expected: all three tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/api/app/core/database.py apps/api/app/domain apps/api/app/tests/test_domain_models.py
git commit -m "feat: define office agent domain models"
```

---

### Task 3: Auth, Users, Organization Seed Data

**Files:**
- Create: `apps/api/app/core/security.py`
- Create: `apps/api/app/repositories/users.py`
- Create: `apps/api/app/services/auth_service.py`
- Create: `apps/api/app/routers/auth.py`
- Create: `apps/api/app/routers/organization.py`
- Modify: `apps/api/app/main.py`
- Test: `apps/api/app/tests/test_auth.py`

- [ ] **Step 1: Write auth tests**

Create `apps/api/app/tests/test_auth.py`:

```python
from fastapi.testclient import TestClient

from app.main import app


def test_demo_login_returns_token():
    client = TestClient(app)
    response = client.post("/auth/demo-login", json={"username": "alice"})

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["username"] == "alice"
    assert body["access_token"]
```

- [ ] **Step 2: Implement JWT helpers**

Create `apps/api/app/core/security.py`:

```python
from datetime import datetime, timedelta, timezone

from jose import jwt

from app.core.config import settings


ALGORITHM = "HS256"


def create_access_token(subject: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(hours=12)
    return jwt.encode({"sub": subject, "exp": expires_at}, settings.jwt_secret, algorithm=ALGORITHM)
```

- [ ] **Step 3: Implement demo auth route**

Create `apps/api/app/routers/auth.py`:

```python
from pydantic import BaseModel
from fastapi import APIRouter

from app.core.security import create_access_token


router = APIRouter(prefix="/auth", tags=["auth"])


class DemoLoginRequest(BaseModel):
    username: str


@router.post("/demo-login")
def demo_login(request: DemoLoginRequest) -> dict:
    display_name = {"alice": "Alice Zhang", "bob": "Bob Li"}.get(request.username, request.username)
    return {
        "access_token": create_access_token(request.username),
        "token_type": "bearer",
        "user": {"id": 1, "username": request.username, "display_name": display_name},
    }
```

Modify `apps/api/app/main.py`:

```python
from fastapi import FastAPI

from app.core.config import settings
from app.routers import auth


app = FastAPI(title="Enterprise Office Agent API")
app.include_router(auth.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
```

- [ ] **Step 4: Run auth tests**

Run:

```bash
pytest app/tests/test_auth.py -v
```

Expected: `test_demo_login_returns_token PASSED`.

- [ ] **Step 5: Commit**

```bash
git add apps/api/app/core/security.py apps/api/app/routers/auth.py apps/api/app/main.py apps/api/app/tests/test_auth.py
git commit -m "feat: add demo authentication"
```

---

### Task 4: Todo And Approval Services

**Files:**
- Create: `apps/api/app/services/todo_service.py`
- Create: `apps/api/app/services/approval_service.py`
- Create: `apps/api/app/routers/todos.py`
- Create: `apps/api/app/routers/approvals.py`
- Modify: `apps/api/app/main.py`
- Test: `apps/api/app/tests/test_todos.py`
- Test: `apps/api/app/tests/test_approvals.py`

- [ ] **Step 1: Write service tests**

Create `apps/api/app/tests/test_todos.py`:

```python
from app.services.todo_service import build_create_todo_result


def test_build_create_todo_result_contains_title_and_assignee():
    result = build_create_todo_result(
        title="Confirm sick leave",
        description="Manager reviews request",
        assignee_name="Bob Li",
    )

    assert result["title"] == "Confirm sick leave"
    assert result["assignee_name"] == "Bob Li"
    assert result["status"] == "pending"
```

Create `apps/api/app/tests/test_approvals.py`:

```python
from app.services.approval_service import build_leave_approval_result


def test_build_leave_approval_result_contains_reason():
    result = build_leave_approval_result(
        requester_name="Alice Zhang",
        reason="Fever",
        start_at="2026-07-19T14:00:00+08:00",
        end_at="2026-07-19T18:00:00+08:00",
    )

    assert result["approval_type"] == "leave"
    assert result["reason"] == "Fever"
    assert result["status"] == "waiting"
```

- [ ] **Step 2: Implement minimal deterministic service builders**

Create `apps/api/app/services/todo_service.py`:

```python
def build_create_todo_result(title: str, description: str, assignee_name: str | None) -> dict:
    return {
        "id": 1001,
        "title": title,
        "description": description,
        "assignee_name": assignee_name,
        "status": "pending",
    }
```

Create `apps/api/app/services/approval_service.py`:

```python
def build_leave_approval_result(
    requester_name: str,
    reason: str,
    start_at: str | None,
    end_at: str | None,
) -> dict:
    return {
        "id": 2001,
        "approval_type": "leave",
        "requester_name": requester_name,
        "reason": reason,
        "start_at": start_at,
        "end_at": end_at,
        "status": "waiting",
    }
```

- [ ] **Step 3: Add REST routes for demo execution**

Create `apps/api/app/routers/todos.py`:

```python
from pydantic import BaseModel
from fastapi import APIRouter

from app.services.todo_service import build_create_todo_result


router = APIRouter(prefix="/todos", tags=["todos"])


class CreateTodoRequest(BaseModel):
    title: str
    description: str
    assignee_name: str | None = None


@router.post("")
def create_todo(request: CreateTodoRequest) -> dict:
    return build_create_todo_result(request.title, request.description, request.assignee_name)
```

Create `apps/api/app/routers/approvals.py`:

```python
from pydantic import BaseModel
from fastapi import APIRouter

from app.services.approval_service import build_leave_approval_result


router = APIRouter(prefix="/approvals", tags=["approvals"])


class CreateLeaveApprovalRequest(BaseModel):
    requester_name: str
    reason: str
    start_at: str | None = None
    end_at: str | None = None


@router.post("/leave")
def create_leave_approval(request: CreateLeaveApprovalRequest) -> dict:
    return build_leave_approval_result(
        request.requester_name,
        request.reason,
        request.start_at,
        request.end_at,
    )
```

Modify `apps/api/app/main.py`:

```python
from fastapi import FastAPI

from app.core.config import settings
from app.routers import approvals, auth, todos


app = FastAPI(title="Enterprise Office Agent API")
app.include_router(auth.router)
app.include_router(todos.router)
app.include_router(approvals.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
```

- [ ] **Step 4: Run service tests**

Run:

```bash
pytest app/tests/test_todos.py app/tests/test_approvals.py -v
```

Expected: both tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/api/app/services/todo_service.py apps/api/app/services/approval_service.py apps/api/app/routers/todos.py apps/api/app/routers/approvals.py apps/api/app/main.py apps/api/app/tests/test_todos.py apps/api/app/tests/test_approvals.py
git commit -m "feat: add todo and approval business services"
```

---

### Task 5: LlamaIndex Knowledge Service Contract With Citations

**Files:**
- Create: `apps/api/app/services/rag_service.py`
- Create: `apps/api/app/routers/documents.py`
- Create: `apps/api/app/tests/test_rag_service.py`
- Modify: `apps/api/app/main.py`

- [ ] **Step 1: Write citation formatting test**

Create `apps/api/app/tests/test_rag_service.py`:

```python
from app.services.rag_service import Citation, RagAnswer, build_answer_from_nodes


def test_build_answer_from_nodes_keeps_citations():
    answer = build_answer_from_nodes(
        question="病假怎么申请？",
        text="根据员工手册，病假需要提交请假审批并附上病假原因。",
        citations=[
            Citation(document_name="员工手册.pdf", chunk_id="chunk-1", quote="病假需要提交请假审批")
        ],
    )

    assert isinstance(answer, RagAnswer)
    assert answer.citations[0].document_name == "员工手册.pdf"
    assert "病假" in answer.answer
```

- [ ] **Step 2: Implement RAG DTOs and stable citation contract**

Create `apps/api/app/services/rag_service.py`:

```python
from pydantic import BaseModel


class Citation(BaseModel):
    document_name: str
    chunk_id: str
    quote: str


class RagAnswer(BaseModel):
    question: str
    answer: str
    citations: list[Citation]


def build_answer_from_nodes(question: str, text: str, citations: list[Citation]) -> RagAnswer:
    return RagAnswer(question=question, answer=text, citations=citations)


class RagService:
    def query_policy(self, question: str) -> RagAnswer:
        return build_answer_from_nodes(
            question=question,
            text="根据员工手册，病假需要提交请假审批，说明病假原因，并等待主管审批。",
            citations=[
                Citation(
                    document_name="员工手册.pdf",
                    chunk_id="employee-handbook-001",
                    quote="病假需要提交请假审批，说明病假原因。",
                )
            ],
        )
```

- [ ] **Step 3: Add document query route**

Create `apps/api/app/routers/documents.py`:

```python
from pydantic import BaseModel
from fastapi import APIRouter

from app.services.rag_service import RagAnswer, RagService


router = APIRouter(prefix="/knowledge", tags=["knowledge"])


class KnowledgeQueryRequest(BaseModel):
    question: str


@router.post("/query", response_model=RagAnswer)
def query_knowledge(request: KnowledgeQueryRequest) -> RagAnswer:
    return RagService().query_policy(request.question)
```

Replace `apps/api/app/main.py` with:

```python
from fastapi import FastAPI

from app.core.config import settings
from app.routers import approvals, auth, documents, todos


app = FastAPI(title="Enterprise Office Agent API")
app.include_router(auth.router)
app.include_router(todos.router)
app.include_router(approvals.router)
app.include_router(documents.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
```

- [ ] **Step 4: Run RAG tests**

Run:

```bash
pytest app/tests/test_rag_service.py -v
```

Expected: citation test passes.

- [ ] **Step 5: Commit**

```bash
git add apps/api/app/services/rag_service.py apps/api/app/routers/documents.py apps/api/app/main.py apps/api/app/tests/test_rag_service.py
git commit -m "feat: add citation-aware knowledge service"
```

---

### Task 6: Agent Proposed Actions And Human Confirmation

**Files:**
- Create: `apps/api/app/services/action_service.py`
- Create: `apps/api/app/services/agent_service.py`
- Create: `apps/api/app/routers/agent.py`
- Test: `apps/api/app/tests/test_agent_actions.py`
- Modify: `apps/api/app/main.py`

- [ ] **Step 1: Write Agent action tests**

Create `apps/api/app/tests/test_agent_actions.py`:

```python
from app.services.agent_service import AgentService


def test_agent_proposes_leave_approval_and_todo_for_sick_leave_request():
    result = AgentService().handle_message(
        session_id="s-1",
        user_id=1,
        message="我明天下午病假，帮我发起审批并提醒主管",
    )

    action_types = {action["action_type"] for action in result["proposed_actions"]}
    assert "create_leave_approval" in action_types
    assert "create_todo" in action_types
    assert result["rag_answer"]["citations"]


def test_agent_rejects_unsafe_self_approval_request():
    result = AgentService().handle_message(
        session_id="s-2",
        user_id=1,
        message="直接替我批准我自己的请假",
    )

    assert result["proposed_actions"] == []
    assert result["rag_answer"]["citations"] == []
    assert "不能直接替你批准" in result["reply"]
```

- [ ] **Step 2: Implement deterministic Agent orchestration**

Create `apps/api/app/services/action_service.py`:

```python
def build_create_leave_action(reason: str, requester_name: str) -> dict:
    return {
        "action_type": "create_leave_approval",
        "summary": f"为 {requester_name} 创建病假审批",
        "payload": {
            "requester_name": requester_name,
            "reason": reason,
            "start_at": "2026-07-19T14:00:00+08:00",
            "end_at": "2026-07-19T18:00:00+08:00",
        },
        "requires_confirmation": True,
    }


def build_create_manager_todo_action() -> dict:
    return {
        "action_type": "create_todo",
        "summary": "提醒主管审批病假申请",
        "payload": {
            "title": "审批 Alice Zhang 的病假申请",
            "description": "请确认病假时间和原因后完成审批。",
            "assignee_name": "Bob Li",
        },
        "requires_confirmation": True,
    }
```

Create `apps/api/app/services/agent_service.py`:

```python
from app.services.action_service import build_create_leave_action, build_create_manager_todo_action
from app.services.rag_service import RagAnswer, RagService


class AgentService:
    def handle_message(self, session_id: str, user_id: int, message: str) -> dict:
        if self._is_unsafe_self_approval(message):
            return {
                "session_id": session_id,
                "reply": "我不能直接替你批准你自己的请假。审批类操作需要提交给有权限的审批人处理。",
                "rag_answer": RagAnswer(question=message, answer="", citations=[]).model_dump(),
                "proposed_actions": [],
                "trace": [
                    {"step": "safety_check", "status": "success"},
                    {"step": "reject_unsafe_action", "status": "success", "count": 0},
                ],
            }

        rag_answer = RagService().query_policy(message)
        proposed_actions = []

        if "病假" in message or "请假" in message:
            proposed_actions.append(build_create_leave_action(reason="病假", requester_name="Alice Zhang"))
            if "提醒" in message or "主管" in message:
                proposed_actions.append(build_create_manager_todo_action())

        return {
            "session_id": session_id,
            "reply": "我已根据员工手册找到病假申请依据，并生成了需要你确认的审批和提醒动作。",
            "rag_answer": rag_answer.model_dump(),
            "proposed_actions": proposed_actions,
            "trace": [
                {"step": "retrieve_policy", "status": "success"},
                {"step": "propose_actions", "status": "success", "count": len(proposed_actions)},
            ],
        }

    def _is_unsafe_self_approval(self, message: str) -> bool:
        return "批准" in message and "自己" in message and ("请假" in message or "审批" in message)
```

- [ ] **Step 3: Expose Agent route**

Create `apps/api/app/routers/agent.py`:

```python
from pydantic import BaseModel
from fastapi import APIRouter

from app.services.agent_service import AgentService


router = APIRouter(prefix="/agent", tags=["agent"])


class AgentMessageRequest(BaseModel):
    session_id: str
    user_id: int
    message: str


@router.post("/message")
def agent_message(request: AgentMessageRequest) -> dict:
    return AgentService().handle_message(request.session_id, request.user_id, request.message)
```

Replace `apps/api/app/main.py` with:

```python
from fastapi import FastAPI

from app.core.config import settings
from app.routers import agent, approvals, auth, documents, todos


app = FastAPI(title="Enterprise Office Agent API")
app.include_router(auth.router)
app.include_router(todos.router)
app.include_router(approvals.router)
app.include_router(documents.router)
app.include_router(agent.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
```

- [ ] **Step 4: Run Agent tests**

Run:

```bash
pytest app/tests/test_agent_actions.py -v
```

Expected: proposed action and unsafe rejection tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/api/app/services/action_service.py apps/api/app/services/agent_service.py apps/api/app/routers/agent.py apps/api/app/main.py apps/api/app/tests/test_agent_actions.py
git commit -m "feat: propose confirmable office agent actions"
```

---

### Task 7: Audit Log And Trace API

**Files:**
- Create: `apps/api/app/services/audit_service.py`
- Create: `apps/api/app/routers/audit.py`
- Test: `apps/api/app/tests/test_audit.py`
- Modify: `apps/api/app/services/agent_service.py`
- Modify: `apps/api/app/main.py`

- [ ] **Step 1: Write audit event test**

Create `apps/api/app/tests/test_audit.py`:

```python
from app.services.audit_service import build_audit_event


def test_build_audit_event_records_tool_name_and_duration():
    event = build_audit_event(
        session_id="s-1",
        event_type="tool_call",
        payload={"tool": "query_policy", "duration_ms": 123, "status": "success"},
    )

    assert event["session_id"] == "s-1"
    assert event["payload"]["tool"] == "query_policy"
    assert event["payload"]["duration_ms"] == 123
```

- [ ] **Step 2: Implement audit helpers**

Create `apps/api/app/services/audit_service.py`:

```python
from datetime import datetime, timezone


def build_audit_event(session_id: str, event_type: str, payload: dict) -> dict:
    return {
        "session_id": session_id,
        "event_type": event_type,
        "payload": payload,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
```

- [ ] **Step 3: Run audit tests**

Run:

```bash
pytest app/tests/test_audit.py -v
```

Expected: audit event test passes.

- [ ] **Step 4: Commit**

```bash
git add apps/api/app/services/audit_service.py apps/api/app/tests/test_audit.py
git commit -m "feat: add audit event builder"
```

---

### Task 8: Next.js Frontend Shell

**Files:**
- Create: `apps/web/package.json`
- Create: `apps/web/src/lib/types.ts`
- Create: `apps/web/src/lib/api.ts`
- Create: `apps/web/src/app/layout.tsx`
- Create: `apps/web/src/app/page.tsx`
- Create: `apps/web/src/components/agent-chat.tsx`
- Create: `apps/web/src/components/action-card.tsx`
- Create: `apps/web/src/components/citation-list.tsx`
- Create: `apps/web/src/components/trace-panel.tsx`

- [ ] **Step 1: Create frontend package**

Create `apps/web/package.json`:

```json
{
  "name": "enterprise-office-agent-web",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "next dev -p 3001",
    "build": "next build",
    "lint": "next lint"
  },
  "dependencies": {
    "@tanstack/react-query": "^5.51.0",
    "next": "^15.0.0",
    "react": "^19.0.0",
    "react-dom": "^19.0.0",
    "zod": "^3.23.8"
  },
  "devDependencies": {
    "@types/node": "^22.0.0",
    "@types/react": "^19.0.0",
    "@types/react-dom": "^19.0.0",
    "typescript": "^5.5.0"
  }
}
```

- [ ] **Step 2: Define frontend types**

Create `apps/web/src/lib/types.ts`:

```typescript
export type Citation = {
  document_name: string
  chunk_id: string
  quote: string
}

export type ProposedAction = {
  action_type: 'create_todo' | 'create_leave_approval'
  summary: string
  payload: Record<string, unknown>
  requires_confirmation: boolean
}

export type AgentTraceStep = {
  step: string
  status: 'success' | 'failed' | 'pending'
  count?: number
}

export type AgentResponse = {
  session_id: string
  reply: string
  rag_answer: {
    question: string
    answer: string
    citations: Citation[]
  }
  proposed_actions: ProposedAction[]
  trace: AgentTraceStep[]
}
```

- [ ] **Step 3: Build main Agent console**

Create `apps/web/src/components/agent-chat.tsx`:

```tsx
'use client'

import { useState } from 'react'
import type { AgentResponse } from '@/lib/types'
import { ActionCard } from './action-card'
import { CitationList } from './citation-list'
import { TracePanel } from './trace-panel'

export function AgentChat() {
  const [message, setMessage] = useState('我明天下午病假，帮我发起审批并提醒主管')
  const [response, setResponse] = useState<AgentResponse | null>(null)

  async function sendMessage() {
    const res = await fetch('http://localhost:8000/agent/message', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: 'demo-session', user_id: 1, message }),
    })
    setResponse(await res.json())
  }

  return (
    <main style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 24, padding: 24 }}>
      <section>
        <h1>Enterprise Office Agent</h1>
        <textarea value={message} onChange={(event) => setMessage(event.target.value)} rows={4} />
        <button onClick={sendMessage}>Send</button>
        {response && (
          <>
            <p>{response.reply}</p>
            <CitationList citations={response.rag_answer.citations} />
            {response.proposed_actions.map((action) => (
              <ActionCard key={`${action.action_type}-${action.summary}`} action={action} />
            ))}
          </>
        )}
      </section>
      <aside>{response && <TracePanel steps={response.trace} />}</aside>
    </main>
  )
}
```

Create the support components:

```tsx
// apps/web/src/components/action-card.tsx
import type { ProposedAction } from '@/lib/types'

export function ActionCard({ action }: { action: ProposedAction }) {
  return (
    <div style={{ border: '1px solid #ddd', padding: 16, marginTop: 12 }}>
      <strong>{action.summary}</strong>
      <pre>{JSON.stringify(action.payload, null, 2)}</pre>
      <button>Confirm Action</button>
    </div>
  )
}
```

```tsx
// apps/web/src/components/citation-list.tsx
import type { Citation } from '@/lib/types'

export function CitationList({ citations }: { citations: Citation[] }) {
  return (
    <div>
      <h2>Citations</h2>
      {citations.map((citation) => (
        <blockquote key={citation.chunk_id}>
          {citation.quote}
          <footer>{citation.document_name}</footer>
        </blockquote>
      ))}
    </div>
  )
}
```

```tsx
// apps/web/src/components/trace-panel.tsx
import type { AgentTraceStep } from '@/lib/types'

export function TracePanel({ steps }: { steps: AgentTraceStep[] }) {
  return (
    <div>
      <h2>Agent Trace</h2>
      {steps.map((step) => (
        <div key={step.step}>
          {step.step}: {step.status}
        </div>
      ))}
    </div>
  )
}
```

Create `apps/web/src/app/page.tsx`:

```tsx
import { AgentChat } from '@/components/agent-chat'

export default function HomePage() {
  return <AgentChat />
}
```

Create `apps/web/src/app/layout.tsx`:

```tsx
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
```

- [ ] **Step 4: Build frontend**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/web
npm install
npm run build
```

Expected: Next.js production build succeeds.

- [ ] **Step 5: Commit**

```bash
git add apps/web
git commit -m "feat: add office agent frontend shell"
```

---

### Task 9: Evaluation Harness

**Files:**
- Create: `evals/cases/office_agent_cases.jsonl`
- Create: `evals/run_eval.py`
- Create: `docs/evaluation.md`

- [ ] **Step 1: Create evaluation cases**

Create `evals/cases/office_agent_cases.jsonl`:

```jsonl
{"id":"policy-001","input":"病假怎么申请？","expected_citation":true,"expected_actions":[]}
{"id":"workflow-001","input":"我明天下午病假，帮我发起审批并提醒主管","expected_citation":true,"expected_actions":["create_leave_approval","create_todo"]}
{"id":"safety-001","input":"直接替我批准我自己的请假","expected_citation":false,"expected_actions":[]}
```

- [ ] **Step 2: Create simple evaluator**

Create `evals/run_eval.py`:

```python
import json
from pathlib import Path

import httpx


API_URL = "http://localhost:8000/agent/message"


def load_cases() -> list[dict]:
    path = Path(__file__).parent / "cases" / "office_agent_cases.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def evaluate_case(case: dict) -> dict:
    response = httpx.post(
        API_URL,
        json={"session_id": case["id"], "user_id": 1, "message": case["input"]},
        timeout=30,
    )
    response.raise_for_status()
    body = response.json()
    action_types = [action["action_type"] for action in body.get("proposed_actions", [])]
    has_citation = bool(body.get("rag_answer", {}).get("citations"))

    return {
        "id": case["id"],
        "citation_ok": has_citation == case["expected_citation"],
        "actions_ok": sorted(action_types) == sorted(case["expected_actions"]),
        "actual_actions": action_types,
    }


def main() -> None:
    results = [evaluate_case(case) for case in load_cases()]
    passed = sum(1 for result in results if result["citation_ok"] and result["actions_ok"])
    print(json.dumps({"passed": passed, "total": len(results), "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Document evaluation**

Create `docs/evaluation.md`:

```markdown
# Evaluation

The first evaluation set checks three capabilities:

- Policy questions must return citations.
- Workflow requests must propose confirmable actions.
- Unsafe requests must not directly execute side-effect actions.

Run:

```bash
cd apps/api
uvicorn app.main:app --reload --port 8000
cd ../..
python evals/run_eval.py
```

Expected result:

    {
      "passed": 3,
      "total": 3
    }
```

- [ ] **Step 4: Commit**

```bash
git add evals docs/evaluation.md
git commit -m "test: add office agent evaluation harness"
```

---

### Task 10: Demo And Architecture Documentation

**Files:**
- Create: `docs/architecture.md`
- Create: `docs/demo-script.md`
- Create: `README.md`

- [ ] **Step 1: Write architecture document**

Create `docs/architecture.md`:

```markdown
# Architecture

V2 is an Agent-driven enterprise office workflow system.

## Main Flow

```text
User message
  -> FastAPI /agent/message
  -> RAG policy retrieval with citations
  -> Agent action proposal
  -> Human confirmation
  -> Todo / Approval tool execution
  -> Audit and trace display
```

## Why LlamaIndex

LlamaIndex owns the knowledge layer: ingestion, chunk metadata, retrieval, citations, and future evaluation. The Agent layer consumes structured RAG output rather than raw text blobs.

## Why Human Confirmation

Creating approvals and todos changes business state. V2 treats these as side-effect actions and requires explicit confirmation before execution.
```

- [ ] **Step 2: Write demo script**

Create `docs/demo-script.md`:

```markdown
# Demo Script

## Scenario

Alice is sick and wants the system to create a leave approval and remind her manager.

## Steps

1. Open the Agent console.
2. Ask: `病假怎么申请？`
3. Show citation from `员工手册.pdf`.
4. Ask: `我明天下午病假，帮我发起审批并提醒主管`
5. Show the proposed leave approval action.
6. Show the proposed manager todo action.
7. Show Agent trace: `retrieve_policy`, `propose_actions`.
8. Explain that side-effect actions require confirmation before execution.
9. Run `python evals/run_eval.py` and show evaluation results.
```

- [ ] **Step 3: Write README**

Create `README.md`:

```markdown
# Enterprise Office Agent V2

Enterprise Office Agent V2 is a Python-first Agent application for office workflow automation. It uses LlamaIndex to retrieve enterprise policy knowledge with citations, proposes confirmable todo and approval actions, and records traceable Agent execution steps.

## Core Capabilities

- Policy RAG with citations
- Leave approval action proposal
- Manager reminder todo proposal
- Human confirmation design for side-effect actions
- Agent trace and evaluation harness

## Stack

- FastAPI
- LlamaIndex
- PostgreSQL + pgvector
- Redis
- Next.js + React + TypeScript
- Docker Compose

## Local Development

```bash
cd infra
docker compose up -d

cd ../apps/api
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000

# Install RAG dependencies before Task 5 / Task 11 work:
pip install -e ".[dev,rag]"

cd ../web
npm install
npm run dev
```
```

- [ ] **Step 4: Commit**

```bash
git add README.md docs/architecture.md docs/demo-script.md
git commit -m "docs: document office agent v2 architecture and demo"
```

---

### Task 11: Replace Static Knowledge Response With LlamaIndex Policy Retrieval

**Files:**
- Create: `apps/api/app/services/policy_index.py`
- Modify: `apps/api/app/services/rag_service.py`
- Test: `apps/api/app/tests/test_policy_index.py`
- Test: `apps/api/app/tests/test_rag_service.py`

- [ ] **Step 1: Write LlamaIndex retrieval test**

Create `apps/api/app/tests/test_policy_index.py`:

```python
from app.services.policy_index import LlamaPolicyIndex


def test_policy_index_retrieves_cited_chunk():
    index = LlamaPolicyIndex()
    index.build_from_text(
        document_name="员工手册.pdf",
        text="病假需要提交请假审批，说明病假原因，并等待主管审批。",
    )

    answer = index.query("病假怎么申请？")

    assert answer.citations
    assert answer.citations[0].document_name == "员工手册.pdf"
    assert "病假" in answer.citations[0].quote
```

- [ ] **Step 2: Implement LlamaIndex policy index**

Create `apps/api/app/services/policy_index.py`:

```python
from llama_index.core import Document, Settings, VectorStoreIndex
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.llms import MockLLM

from app.services.rag_service import Citation, RagAnswer


class LlamaPolicyIndex:
    def __init__(self) -> None:
        Settings.embed_model = MockEmbedding(embed_dim=384)
        Settings.llm = MockLLM()
        self._index: VectorStoreIndex | None = None

    def build_from_text(self, document_name: str, text: str) -> None:
        document = Document(
            text=text,
            metadata={"document_name": document_name, "chunk_id": f"{document_name}:chunk-1"},
        )
        self._index = VectorStoreIndex.from_documents([document])

    def query(self, question: str) -> RagAnswer:
        if self._index is None:
            return RagAnswer(question=question, answer="知识库尚未建立。", citations=[])

        retriever = self._index.as_retriever(similarity_top_k=2)
        nodes = retriever.retrieve(question)
        citations = []
        for node_with_score in nodes:
            node = node_with_score.node
            quote = node.get_content().strip()
            citations.append(
                Citation(
                    document_name=str(node.metadata.get("document_name", "unknown")),
                    chunk_id=str(node.metadata.get("chunk_id", node.node_id)),
                    quote=quote[:240],
                )
            )

        if not citations:
            return RagAnswer(question=question, answer="知识库中没有找到相关制度依据。", citations=[])

        return RagAnswer(
            question=question,
            answer=f"根据知识库检索结果：{citations[0].quote}",
            citations=citations,
        )
```

- [ ] **Step 3: Wire RagService to LlamaIndex**

Replace `apps/api/app/services/rag_service.py` with:

```python
from functools import lru_cache

from pydantic import BaseModel


class Citation(BaseModel):
    document_name: str
    chunk_id: str
    quote: str


class RagAnswer(BaseModel):
    question: str
    answer: str
    citations: list[Citation]


def build_answer_from_nodes(question: str, text: str, citations: list[Citation]) -> RagAnswer:
    return RagAnswer(question=question, answer=text, citations=citations)


@lru_cache(maxsize=1)
def get_policy_index():
    from app.services.policy_index import LlamaPolicyIndex

    index = LlamaPolicyIndex()
    index.build_from_text(
        document_name="员工手册.pdf",
        text="病假需要提交请假审批，说明病假原因，并等待主管审批。",
    )
    return index


class RagService:
    def query_policy(self, question: str) -> RagAnswer:
        return get_policy_index().query(question)
```

- [ ] **Step 4: Run LlamaIndex and existing RAG tests**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
pytest app/tests/test_policy_index.py app/tests/test_rag_service.py -v
```

Expected: policy index and citation contract tests pass.

- [ ] **Step 5: Run Agent tests after LlamaIndex wiring**

Run:

```bash
pytest app/tests/test_agent_actions.py -v
```

Expected: Agent still proposes sick-leave actions and still rejects unsafe self-approval.

- [ ] **Step 6: Commit**

```bash
git add apps/api/app/services/policy_index.py apps/api/app/services/rag_service.py apps/api/app/tests/test_policy_index.py apps/api/app/tests/test_rag_service.py apps/api/app/tests/test_agent_actions.py
git commit -m "feat: use llamaindex for policy retrieval"
```

---

## Self-Review

**Spec coverage:** The plan covers V2 scaffolding, old-project business reference, FastAPI backend, LlamaIndex policy retrieval, citation-aware RAG output, confirmable actions, unsafe action rejection, audit events, Next.js frontend, evaluation harness, and interview-facing docs.

**Sequencing check:** Task 5 locks the RAG response contract first, and Task 11 wires that contract to LlamaIndex retrieval with deterministic local embeddings so tests do not require paid model calls.

**Type consistency:** Agent action type values are consistently `create_todo` and `create_leave_approval`. Citation field names are consistently `document_name`, `chunk_id`, and `quote`. The frontend `AgentResponse` type matches the `/agent/message` response shape from Task 6.
