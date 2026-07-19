# Phase 3 Persistence And Audit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move the Agent action lifecycle, audit trail, and knowledge document metadata from process memory into SQLModel persistence while keeping the local demo easy to run.

**Architecture:** Use SQLModel repositories as the persistence boundary and keep services responsible for business orchestration. The default local database becomes SQLite for reliable interview demos and tests, while PostgreSQL remains available through `DATABASE_URL`. LlamaIndex retrieval stays in memory for now, rebuilt from persisted knowledge document text.

**Tech Stack:** FastAPI, SQLModel, SQLite local demo database, PostgreSQL-ready configuration, Pydantic, pytest, ruff, LlamaIndex Core.

---

## File Structure

- Modify `apps/api/app/core/config.py`
  - Use SQLite as the default local `database_url`.
- Modify `apps/api/app/core/database.py`
  - Support SQLite `check_same_thread=False`.
  - Import all SQLModel domain modules before creating tables.
  - Add `reset_database()` for tests.
- Modify `.gitignore`
  - Ignore local SQLite database files.
- Modify `apps/api/app/domain/agent.py`
  - Add `action_id`, `requires_confirmation`, and `execution_result`.
  - Replace PostgreSQL-only `JSONB` with portable `JSON`.
- Modify `apps/api/app/domain/audit.py`
  - Replace PostgreSQL-only `JSONB` with portable `JSON`.
- Modify `apps/api/app/domain/documents.py`
  - Add `document_id`, `text`, and `chunk_count`.
  - Keep `storage_path` optional for later file-backed storage.
- Create `apps/api/app/repositories/actions.py`
  - Persist proposed actions and updates.
- Create `apps/api/app/repositories/audit.py`
  - Persist audit events and list by session.
- Create `apps/api/app/repositories/documents.py`
  - Upsert/list/delete knowledge documents.
- Modify `apps/api/app/services/action_service.py`
  - Replace `_ACTION_STORE` with repository reads/writes.
- Modify `apps/api/app/services/audit_service.py`
  - Persist audit events by default.
  - Return persisted session events from the audit route.
- Modify `apps/api/app/services/knowledge_base_service.py`
  - Store uploaded document text and metadata through the repository.
  - Rebuild the LlamaIndex in-memory index from persisted documents.
- Modify `apps/api/app/routers/audit.py`
  - Return persisted events for the requested session.
- Add tests:
  - `apps/api/app/tests/test_database.py`
  - `apps/api/app/tests/test_action_persistence.py`
  - `apps/api/app/tests/test_audit_persistence.py`
  - `apps/api/app/tests/test_knowledge_document_persistence.py`
- Modify docs:
  - `README.md`
  - `docs/architecture.md`
  - `docs/demo-script.md`

---

### Task 1: Database Boundary And Portable Domain Models

**Files:**
- Modify: `.gitignore`
- Modify: `apps/api/app/core/config.py`
- Modify: `apps/api/app/core/database.py`
- Modify: `apps/api/app/domain/agent.py`
- Modify: `apps/api/app/domain/audit.py`
- Modify: `apps/api/app/domain/documents.py`
- Create: `apps/api/app/tests/test_database.py`

- [ ] **Step 1: Write failing database test**

Create `apps/api/app/tests/test_database.py`:

```python
from sqlmodel import Session, select

from app.core.database import create_db_and_tables, engine, reset_database
from app.domain.agent import AgentAction, AgentActionType


def setup_function() -> None:
    reset_database()


def test_database_persists_json_action_payload():
    create_db_and_tables()

    with Session(engine) as session:
        action = AgentAction(
            action_id="db-action-1",
            session_id="db-session",
            action_type=AgentActionType.CREATE_TODO,
            summary="Create manager todo",
            payload={"title": "Review leave request"},
        )
        session.add(action)
        session.commit()

    with Session(engine) as session:
        stored_action = session.exec(
            select(AgentAction).where(AgentAction.action_id == "db-action-1")
        ).one()

    assert stored_action.payload["title"] == "Review leave request"
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_database.py -v
```

Expected: failure because current default database points to PostgreSQL and domain JSON columns use PostgreSQL-only `JSONB`.

- [ ] **Step 3: Implement portable database setup**

Modify `apps/api/app/core/config.py`:

```python
database_url: str = "sqlite:///./office_agent.db"
```

Modify `apps/api/app/core/database.py`:

```python
from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from app.core.config import settings


def _connect_args(database_url: str) -> dict[str, object]:
    if database_url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


engine = create_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=not settings.database_url.startswith("sqlite"),
    connect_args=_connect_args(settings.database_url),
)


def _import_domain_models() -> None:
    from app.domain import agent, approvals, audit, documents, organization, todos, users  # noqa: F401


def create_db_and_tables() -> None:
    _import_domain_models()
    SQLModel.metadata.create_all(engine)


def reset_database() -> None:
    _import_domain_models()
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    create_db_and_tables()
    with Session(engine) as session:
        yield session
```

Add to `.gitignore`:

```text
*.db
*.db-shm
*.db-wal
```

- [ ] **Step 4: Update domain JSON fields**

In `apps/api/app/domain/agent.py` and `apps/api/app/domain/audit.py`, replace:

```python
from sqlalchemy.dialects.postgresql import JSONB
```

with:

```python
from sqlalchemy import JSON, Column
```

Add fields to `AgentAction`:

```python
action_id: str = Field(default="", index=True, unique=True)
requires_confirmation: bool = True
execution_result: dict | None = Field(default=None, sa_column=Column(JSON))
```

In `apps/api/app/domain/documents.py`, add:

```python
document_id: str = Field(default="", index=True, unique=True)
text: str = ""
storage_path: str = ""
chunk_count: int = 0
```

- [ ] **Step 5: Verify database test passes**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_database.py app/tests/test_domain_models.py -v
.venv/bin/ruff check app
```

Expected: selected tests pass and ruff reports no issues.

- [ ] **Step 6: Commit database boundary**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add .gitignore apps/api/app/core/config.py apps/api/app/core/database.py apps/api/app/domain/agent.py apps/api/app/domain/audit.py apps/api/app/domain/documents.py apps/api/app/tests/test_database.py
git commit -m "feat: add portable persistence boundary"
```

---

### Task 2: Persist Agent Action Lifecycle

**Files:**
- Create: `apps/api/app/repositories/actions.py`
- Modify: `apps/api/app/services/action_service.py`
- Create: `apps/api/app/tests/test_action_persistence.py`

- [ ] **Step 1: Write failing persistence tests**

Create `apps/api/app/tests/test_action_persistence.py`:

```python
from app.core.database import reset_database
from app.repositories.actions import get_action_by_action_id
from app.services.action_service import confirm_action, register_proposed_actions


def setup_function() -> None:
    reset_database()


def test_register_proposed_actions_persists_action():
    actions = register_proposed_actions(
        session_id="persist-action-1",
        actions=[
            {
                "action_type": "create_todo",
                "summary": "提醒主管审批病假申请",
                "payload": {
                    "title": "审批 Alice Zhang 的病假申请",
                    "description": "请确认病假时间和原因后完成审批。",
                    "assignee_name": "Bob Li",
                },
                "requires_confirmation": True,
            }
        ],
    )

    stored_action = get_action_by_action_id(actions[0]["action_id"])

    assert stored_action is not None
    assert stored_action.status == "proposed"
    assert stored_action.payload["title"] == "审批 Alice Zhang 的病假申请"


def test_confirm_action_updates_persisted_status_and_result():
    actions = register_proposed_actions(
        session_id="persist-action-2",
        actions=[
            {
                "action_type": "create_leave_approval",
                "summary": "为 Alice Zhang 创建病假审批",
                "payload": {
                    "requester_name": "Alice Zhang",
                    "reason": "病假",
                    "start_at": "2026-07-19T14:00:00+08:00",
                    "end_at": "2026-07-19T18:00:00+08:00",
                },
                "requires_confirmation": True,
            }
        ],
    )

    confirmed_action = confirm_action(actions[0]["action_id"])
    stored_action = get_action_by_action_id(actions[0]["action_id"])

    assert confirmed_action["status"] == "executed"
    assert stored_action is not None
    assert stored_action.status == "executed"
    assert stored_action.execution_result["approval_type"] == "leave"
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_action_persistence.py -v
```

Expected: failure because `app.repositories.actions` does not exist.

- [ ] **Step 3: Implement action repository**

Create `apps/api/app/repositories/actions.py` with functions:

```python
from sqlmodel import Session, select

from app.core.database import create_db_and_tables, engine
from app.domain.agent import AgentAction, AgentActionStatus, AgentActionType


def create_proposed_action(action: dict[str, object]) -> AgentAction:
    create_db_and_tables()
    with Session(engine) as session:
        db_action = AgentAction(
            action_id=str(action["action_id"]),
            session_id=str(action["session_id"]),
            action_type=AgentActionType(str(action["action_type"])),
            summary=str(action["summary"]),
            payload=dict(action["payload"]),
            requires_confirmation=bool(action["requires_confirmation"]),
            status=AgentActionStatus.PROPOSED,
        )
        session.add(db_action)
        session.commit()
        session.refresh(db_action)
        return db_action


def get_action_by_action_id(action_id: str) -> AgentAction | None:
    create_db_and_tables()
    with Session(engine) as session:
        return session.exec(select(AgentAction).where(AgentAction.action_id == action_id)).first()


def update_action_status(
    action_id: str,
    status: AgentActionStatus,
    execution_result: dict[str, object] | None,
) -> AgentAction:
    create_db_and_tables()
    with Session(engine) as session:
        action = session.exec(select(AgentAction).where(AgentAction.action_id == action_id)).one()
        action.status = status
        action.execution_result = execution_result
        session.add(action)
        session.commit()
        session.refresh(action)
        return action
```

- [ ] **Step 4: Wire action service to repository**

Replace `_ACTION_STORE` reads/writes in `apps/api/app/services/action_service.py` with repository calls. Convert `AgentAction` rows back into response dictionaries with:

```python
def _action_to_response(action: AgentAction, audit_event: dict[str, object] | None = None) -> dict[str, object]:
    return {
        "action_id": action.action_id,
        "session_id": action.session_id,
        "action_type": action.action_type,
        "summary": action.summary,
        "payload": action.payload,
        "requires_confirmation": action.requires_confirmation,
        "status": action.status,
        "execution_result": action.execution_result,
        "audit_event": audit_event,
    }
```

- [ ] **Step 5: Verify action persistence**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_action_persistence.py app/tests/test_action_lifecycle.py -v
.venv/bin/ruff check app
```

Expected: selected tests pass and ruff reports no issues.

- [ ] **Step 6: Commit action persistence**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/repositories/actions.py apps/api/app/services/action_service.py apps/api/app/tests/test_action_persistence.py
git commit -m "feat: persist agent actions"
```

---

### Task 3: Persist Audit Events

**Files:**
- Create: `apps/api/app/repositories/audit.py`
- Modify: `apps/api/app/services/audit_service.py`
- Modify: `apps/api/app/routers/audit.py`
- Create: `apps/api/app/tests/test_audit_persistence.py`

- [ ] **Step 1: Write failing audit persistence tests**

Create `apps/api/app/tests/test_audit_persistence.py`:

```python
from fastapi.testclient import TestClient

from app.core.database import reset_database
from app.main import app
from app.services.audit_service import build_audit_event


def setup_function() -> None:
    reset_database()


def test_build_audit_event_persists_event():
    build_audit_event(
        session_id="audit-persist-1",
        event_type="tool_call",
        payload={"tool": "query_policy", "status": "success"},
    )

    client = TestClient(app)
    response = client.get("/audit/sessions/audit-persist-1/events")

    assert response.status_code == 200
    body = response.json()
    assert body["events"][0]["event_type"] == "tool_call"
    assert body["events"][0]["payload"]["tool"] == "query_policy"
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_audit_persistence.py -v
```

Expected: failure because audit events are not listed from persistence yet.

- [ ] **Step 3: Implement audit repository and service wiring**

Create `apps/api/app/repositories/audit.py`:

```python
from sqlmodel import Session, select

from app.core.database import create_db_and_tables, engine
from app.domain.audit import AuditEvent


def create_audit_event(session_id: str, event_type: str, payload: dict[str, object]) -> AuditEvent:
    create_db_and_tables()
    with Session(engine) as session:
        event = AuditEvent(session_id=session_id, event_type=event_type, payload=payload)
        session.add(event)
        session.commit()
        session.refresh(event)
        return event


def list_audit_events(session_id: str) -> list[AuditEvent]:
    create_db_and_tables()
    with Session(engine) as session:
        return list(
            session.exec(
                select(AuditEvent)
                .where(AuditEvent.session_id == session_id)
                .order_by(AuditEvent.created_at)
            )
        )
```

Update `audit_service.py`:

- `build_audit_event(..., persist: bool = True)` persists by default.
- `list_session_events(session_id)` returns persisted events.
- `build_demo_session_events` returns persisted events if present, otherwise a non-persisted fallback trace.

- [ ] **Step 4: Verify audit tests**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_audit_persistence.py app/tests/test_audit.py app/tests/test_action_lifecycle.py -v
.venv/bin/ruff check app
```

Expected: selected tests pass and ruff reports no issues.

- [ ] **Step 5: Commit audit persistence**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/repositories/audit.py apps/api/app/services/audit_service.py apps/api/app/routers/audit.py apps/api/app/tests/test_audit_persistence.py
git commit -m "feat: persist audit events"
```

---

### Task 4: Persist Knowledge Document Metadata

**Files:**
- Create: `apps/api/app/repositories/documents.py`
- Modify: `apps/api/app/services/knowledge_base_service.py`
- Create: `apps/api/app/tests/test_knowledge_document_persistence.py`

- [ ] **Step 1: Write failing knowledge persistence tests**

Create `apps/api/app/tests/test_knowledge_document_persistence.py`:

```python
from app.core.database import reset_database
from app.repositories.documents import get_document_by_document_id
from app.services.knowledge_base_service import knowledge_base


def setup_function() -> None:
    reset_database()
    knowledge_base.reset_to_seed_documents()


def test_ingested_knowledge_document_metadata_is_persisted():
    document = knowledge_base.ingest_text_document(
        filename="报销制度.md",
        text="报销需要提交发票和预算审批记录。",
    )

    stored_document = get_document_by_document_id(document.document_id)

    assert stored_document is not None
    assert stored_document.filename == "报销制度.md"
    assert stored_document.chunk_count == 1
    assert stored_document.status == "indexed"
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_knowledge_document_persistence.py -v
```

Expected: failure because `app.repositories.documents` does not exist.

- [ ] **Step 3: Implement document repository**

Create `apps/api/app/repositories/documents.py` with:

```python
from sqlmodel import Session, select

from app.core.database import create_db_and_tables, engine
from app.domain.documents import DocumentStatus, KnowledgeDocument


def upsert_document(
    document_id: str,
    filename: str,
    text: str,
    chunk_count: int,
) -> KnowledgeDocument:
    create_db_and_tables()
    with Session(engine) as session:
        document = session.exec(
            select(KnowledgeDocument).where(KnowledgeDocument.document_id == document_id)
        ).first()
        if document is None:
            document = KnowledgeDocument(document_id=document_id, filename=filename)
        document.filename = filename
        document.text = text
        document.storage_path = ""
        document.status = DocumentStatus.INDEXED
        document.chunk_count = chunk_count
        session.add(document)
        session.commit()
        session.refresh(document)
        return document


def list_documents() -> list[KnowledgeDocument]:
    create_db_and_tables()
    with Session(engine) as session:
        return list(session.exec(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at)))


def get_document_by_document_id(document_id: str) -> KnowledgeDocument | None:
    create_db_and_tables()
    with Session(engine) as session:
        return session.exec(
            select(KnowledgeDocument).where(KnowledgeDocument.document_id == document_id)
        ).first()


def delete_all_documents() -> None:
    create_db_and_tables()
    with Session(engine) as session:
        for document in session.exec(select(KnowledgeDocument)):
            session.delete(document)
        session.commit()
```

- [ ] **Step 4: Wire knowledge base service to repository**

Update `KnowledgeBaseService` to:

- Use `upsert_document` in `ingest_text_document`.
- Use `list_documents` in `list_documents`.
- Use persisted documents to rebuild the LlamaIndex index.
- Use `delete_all_documents` in `reset_to_seed_documents`.

- [ ] **Step 5: Verify knowledge persistence**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_knowledge_document_persistence.py app/tests/test_knowledge_ingestion.py app/tests/test_rag_service.py -v
.venv/bin/ruff check app
```

Expected: selected tests pass and ruff reports no issues.

- [ ] **Step 6: Commit knowledge document persistence**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/repositories/documents.py apps/api/app/services/knowledge_base_service.py apps/api/app/tests/test_knowledge_document_persistence.py
git commit -m "feat: persist knowledge documents"
```

---

### Task 5: Documentation And Full Verification

**Files:**
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Modify: `docs/demo-script.md`

- [ ] **Step 1: Update docs**

Document:

- SQLite default local persistence.
- PostgreSQL via `DATABASE_URL`.
- Persisted action lifecycle.
- Persisted audit events.
- Persisted knowledge document metadata with in-memory LlamaIndex rebuild.

- [ ] **Step 2: Run full verification**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests -v
.venv/bin/ruff check app

cd /Users/lei/cursor/zhi_neng_v2
apps/api/.venv/bin/pytest evals/test_run_eval.py -v
apps/api/.venv/bin/python evals/run_eval.py

cd /Users/lei/cursor/zhi_neng_v2/apps/web
npm run lint
npm run build

cd /Users/lei/cursor/zhi_neng_v2
git status --short
```

Expected:

- backend tests pass
- ruff passes
- eval runner unit test passes
- eval reports `4/4`
- frontend lint and build pass
- git status only shows intended doc changes before commit

- [ ] **Step 3: Commit docs**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add README.md docs/architecture.md docs/demo-script.md
git commit -m "docs: document persistence phase"
```

---

## Self-Review

**Spec coverage:** The plan covers the approved Phase 3 scope: action persistence, audit persistence, knowledge document metadata persistence, local SQLite reliability, and PostgreSQL-ready configuration.

**Placeholder scan:** No placeholder markers or undefined implementation tasks remain.

**Type consistency:** Action statuses remain `proposed`, `executed`, and `rejected` in API responses. Knowledge document summary fields remain `document_id`, `filename`, `status`, `chunk_count`, and `created_at`. Citation fields remain `document_name`, `chunk_id`, and `quote`.
