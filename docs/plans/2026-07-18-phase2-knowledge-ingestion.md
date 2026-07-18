# Phase 2 Knowledge Ingestion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the built-in policy demo into a knowledge ingestion loop where users can add policy documents, rebuild the LlamaIndex index, query the new content with citations, and verify the behavior with evals.

**Architecture:** Keep the current deterministic local demo posture, but replace the hardcoded `RagService` seed-only index with a shared `KnowledgeBaseService`. The service owns document records, chunk records, LlamaIndex rebuilds, and query delegation. FastAPI exposes ingestion/list/query routes, the frontend adds a compact knowledge manager, and evals verify uploaded policy retrieval.

**Tech Stack:** FastAPI, Pydantic, LlamaIndex Core, pytest, ruff, Next.js, React, TypeScript, Zod.

---

## File Structure

- Create `apps/api/app/services/knowledge_base_service.py`
  - Owns demo document records and chunk records.
  - Seeds the default employee handbook sections.
  - Rebuilds the LlamaIndex policy index after ingestion.
  - Exposes `ingest_text_document`, `list_documents`, `query`, and `reset_to_seed_documents`.
- Modify `apps/api/app/services/policy_index.py`
  - Add `PolicyDocument` input records.
  - Add `build_from_documents` so the index can rebuild from multiple documents.
- Modify `apps/api/app/services/rag_service.py`
  - Keep existing `Citation` and `RagAnswer` DTOs.
  - Delegate `RagService.query_policy` to the shared knowledge base service.
- Modify `apps/api/app/routers/documents.py`
  - Keep `POST /knowledge/query`.
  - Add `POST /knowledge/documents`.
  - Add `GET /knowledge/documents`.
- Create `apps/api/app/tests/test_knowledge_ingestion.py`
  - Proves uploaded knowledge is queryable with citations.
  - Proves document listing returns chunk counts and status.
- Modify `evals/run_eval.py`
  - Support per-case `setup_document`.
  - Include lifecycle and ingestion checks in pass criteria.
- Modify `evals/cases/office_agent_cases.jsonl`
  - Add an ingestion case for a newly uploaded policy.
- Modify `apps/web/src/lib/types.ts`
  - Add `KnowledgeDocumentSummary`.
- Modify `apps/web/src/lib/api.ts`
  - Add schemas and functions for ingesting/listing documents.
- Add `apps/web/src/app/api/knowledge/documents/route.ts`
  - Proxy frontend document ingestion/list calls to FastAPI.
- Add `apps/web/src/components/knowledge-manager.tsx`
  - Compact UI for adding a policy document and viewing indexed documents.
- Modify `apps/web/src/components/agent-chat.tsx`
  - Display `KnowledgeManager` in the right rail so the demo remains one coherent workspace.
- Modify docs after implementation:
  - `README.md`
  - `docs/architecture.md`
  - `docs/demo-script.md`
  - `docs/evaluation.md`

---

### Task 1: Backend Knowledge Ingestion Service

**Files:**
- Create: `apps/api/app/tests/test_knowledge_ingestion.py`
- Create: `apps/api/app/services/knowledge_base_service.py`
- Modify: `apps/api/app/services/policy_index.py`
- Modify: `apps/api/app/services/rag_service.py`
- Modify: `apps/api/app/routers/documents.py`

- [ ] **Step 1: Write failing ingestion tests**

Create `apps/api/app/tests/test_knowledge_ingestion.py`:

```python
from fastapi.testclient import TestClient

from app.main import app
from app.services.knowledge_base_service import knowledge_base


def setup_function() -> None:
    knowledge_base.reset_to_seed_documents()


def test_ingested_document_is_queryable_with_citation():
    client = TestClient(app)
    ingest_response = client.post(
        "/knowledge/documents",
        json={
            "filename": "加班调休制度.md",
            "text": "加班调休需要在三个工作日内提交调休申请，并关联加班记录。",
        },
    )

    assert ingest_response.status_code == 200
    assert ingest_response.json()["filename"] == "加班调休制度.md"
    assert ingest_response.json()["chunk_count"] == 1

    query_response = client.post("/knowledge/query", json={"question": "加班调休怎么申请？"})

    assert query_response.status_code == 200
    body = query_response.json()
    assert body["citations"][0]["document_name"] == "加班调休制度.md"
    assert "三个工作日" in body["answer"]


def test_list_documents_returns_seed_and_ingested_documents():
    client = TestClient(app)
    client.post(
        "/knowledge/documents",
        json={
            "filename": "出差制度.md",
            "text": "出差申请需要填写目的地、预算和同行人。",
        },
    )

    response = client.get("/knowledge/documents")

    assert response.status_code == 200
    filenames = [document["filename"] for document in response.json()]
    assert "员工手册.pdf" in filenames
    assert "出差制度.md" in filenames
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_knowledge_ingestion.py -v
```

Expected: failure because `knowledge_base_service.py` and `/knowledge/documents` do not exist yet.

- [ ] **Step 3: Add multi-document policy index support**

Modify `apps/api/app/services/policy_index.py`:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyDocument:
    document_name: str
    text: str


def build_from_documents(self, documents: list[PolicyDocument]) -> None:
    llama_documents = []
    for document in documents:
        chunks = [chunk.strip() for chunk in document.text.splitlines() if chunk.strip()]
        for index, chunk in enumerate(chunks, start=1):
            llama_documents.append(
                Document(
                    text=chunk,
                    metadata={
                        "document_name": document.document_name,
                        "chunk_id": f"{document.document_name}:chunk-{index}",
                    },
                )
            )
    self._document_count = len(llama_documents)
    self._index = VectorStoreIndex.from_documents(llama_documents) if llama_documents else None
```

Keep `build_from_text` as a compatibility wrapper that calls `build_from_documents`.

- [ ] **Step 4: Implement the shared knowledge base service**

Create `apps/api/app/services/knowledge_base_service.py` with:

```python
from dataclasses import dataclass
from datetime import datetime, timezone

from pydantic import BaseModel

from app.services.policy_index import LlamaPolicyIndex, PolicyDocument
from app.services.rag_service import RagAnswer


SEED_DOCUMENTS = [
    PolicyDocument(
        document_name="员工手册.pdf",
        text=(
            "病假需要提交请假审批，说明病假原因，并等待主管审批。\n"
            "年假申请需要提前两个工作日提交，并确认项目交接人。\n"
            "远程办公需要同步直属主管，并在日程中标注在线时间。"
        ),
    )
]


class KnowledgeDocumentSummary(BaseModel):
    document_id: str
    filename: str
    status: str
    chunk_count: int
    created_at: str


@dataclass
class StoredKnowledgeDocument:
    document_id: str
    filename: str
    text: str
    created_at: str


class KnowledgeBaseService:
    def __init__(self) -> None:
        self._documents: dict[str, StoredKnowledgeDocument] = {}
        self._index = LlamaPolicyIndex()
        self.reset_to_seed_documents()

    def reset_to_seed_documents(self) -> None:
        self._documents = {}
        for document in SEED_DOCUMENTS:
            self.ingest_text_document(filename=document.document_name, text=document.text)

    def ingest_text_document(self, filename: str, text: str) -> KnowledgeDocumentSummary:
        clean_filename = filename.strip()
        clean_text = text.strip()
        if not clean_filename:
            raise ValueError("filename is required")
        if not clean_text:
            raise ValueError("text is required")

        document_id = clean_filename
        self._documents[document_id] = StoredKnowledgeDocument(
            document_id=document_id,
            filename=clean_filename,
            text=clean_text,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._rebuild_index()
        return self._summarize(self._documents[document_id])

    def list_documents(self) -> list[KnowledgeDocumentSummary]:
        return [self._summarize(document) for document in self._documents.values()]

    def query(self, question: str) -> RagAnswer:
        return self._index.query(question)

    def _rebuild_index(self) -> None:
        self._index.build_from_documents(
            [
                PolicyDocument(document_name=document.filename, text=document.text)
                for document in self._documents.values()
            ]
        )

    def _summarize(self, document: StoredKnowledgeDocument) -> KnowledgeDocumentSummary:
        chunk_count = len([chunk for chunk in document.text.splitlines() if chunk.strip()])
        return KnowledgeDocumentSummary(
            document_id=document.document_id,
            filename=document.filename,
            status="indexed",
            chunk_count=chunk_count,
            created_at=document.created_at,
        )


knowledge_base = KnowledgeBaseService()
```

- [ ] **Step 5: Wire routes and RagService**

Modify `apps/api/app/services/rag_service.py`:

```python
class RagService:
    def query_policy(self, question: str) -> RagAnswer:
        from app.services.knowledge_base_service import knowledge_base

        return knowledge_base.query(question)
```

Modify `apps/api/app/routers/documents.py`:

```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.knowledge_base_service import KnowledgeDocumentSummary, knowledge_base
from app.services.rag_service import RagAnswer, RagService


class KnowledgeIngestRequest(BaseModel):
    filename: str
    text: str


@router.post("/documents", response_model=KnowledgeDocumentSummary)
def ingest_document(request: KnowledgeIngestRequest) -> KnowledgeDocumentSummary:
    try:
        return knowledge_base.ingest_text_document(request.filename, request.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/documents", response_model=list[KnowledgeDocumentSummary])
def list_documents() -> list[KnowledgeDocumentSummary]:
    return knowledge_base.list_documents()
```

- [ ] **Step 6: Verify tests pass**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests/test_knowledge_ingestion.py app/tests/test_rag_service.py app/tests/test_policy_index.py -v
.venv/bin/ruff check app
```

Expected: all selected tests pass and ruff reports no issues.

- [ ] **Step 7: Commit backend ingestion**

```bash
cd /Users/lei/cursor/zhi_neng_v2
git add apps/api/app/tests/test_knowledge_ingestion.py apps/api/app/services/knowledge_base_service.py apps/api/app/services/policy_index.py apps/api/app/services/rag_service.py apps/api/app/routers/documents.py
git commit -m "feat: add knowledge ingestion service"
```

---

### Task 2: Evaluation Ingestion Coverage

**Files:**
- Modify: `evals/run_eval.py`
- Modify: `evals/cases/office_agent_cases.jsonl`
- Modify: `docs/evaluation.md`

- [ ] **Step 1: Add an eval case that uploads a document before querying**

Append this line to `evals/cases/office_agent_cases.jsonl`:

```json
{"id":"ingest-001","input":"加班调休怎么申请？","expected_citation":true,"expected_actions":[],"expected_document":"加班调休制度.md","setup_document":{"filename":"加班调休制度.md","text":"加班调休需要在三个工作日内提交调休申请，并关联加班记录。"}}
```

- [ ] **Step 2: Update eval runner setup logic**

Modify `evals/run_eval.py` so `evaluate_case` calls:

```python
def setup_case(case: dict) -> None:
    setup_document = case.get("setup_document")
    if setup_document is None:
        return

    response = httpx.post(
        f"{_derive_api_base_url()}/knowledge/documents",
        json=setup_document,
        timeout=30,
        trust_env=False,
    )
    response.raise_for_status()
```

Also verify expected citation document:

```python
citations = body.get("rag_answer", {}).get("citations", [])
expected_document = case.get("expected_document")
document_ok = expected_document is None or (
    bool(citations) and citations[0].get("document_name") == expected_document
)
```

Include `document_ok` in each result and in the pass criteria.

- [ ] **Step 3: Verify eval**

Run the API server on `127.0.0.1:8001`, then:

```bash
cd /Users/lei/cursor/zhi_neng_v2
apps/api/.venv/bin/python evals/run_eval.py
```

Expected summary:

```json
{
  "passed": 4,
  "total": 4
}
```

- [ ] **Step 4: Commit eval update**

```bash
git add evals/run_eval.py evals/cases/office_agent_cases.jsonl docs/evaluation.md
git commit -m "test: evaluate knowledge ingestion"
```

---

### Task 3: Frontend Knowledge Manager

**Files:**
- Modify: `apps/web/src/lib/types.ts`
- Modify: `apps/web/src/lib/api.ts`
- Add: `apps/web/src/app/api/knowledge/documents/route.ts`
- Add: `apps/web/src/components/knowledge-manager.tsx`
- Modify: `apps/web/src/components/agent-chat.tsx`
- Modify: `apps/web/src/app/globals.css`

- [ ] **Step 1: Add frontend types and API functions**

Add `KnowledgeDocumentSummary` to `apps/web/src/lib/types.ts`:

```ts
export type KnowledgeDocumentSummary = {
  document_id: string
  filename: string
  status: 'indexed'
  chunk_count: number
  created_at: string
}
```

Add `listKnowledgeDocuments` and `ingestKnowledgeDocument` to `apps/web/src/lib/api.ts`.

- [ ] **Step 2: Add Next.js proxy route**

Create `apps/web/src/app/api/knowledge/documents/route.ts` with `GET` and `POST` methods that proxy to `http://127.0.0.1:8001/knowledge/documents`.

- [ ] **Step 3: Add compact knowledge manager component**

Create `apps/web/src/components/knowledge-manager.tsx` with:

- filename input
- policy text textarea
- ingest button
- document list showing filename, status, and chunk count
- error/loading states

- [ ] **Step 4: Place manager in the Agent workspace**

Modify `apps/web/src/components/agent-chat.tsx` so the right rail always renders `KnowledgeManager`, with citations and traces shown below it after an Agent response.

- [ ] **Step 5: Verify frontend**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/web
npm run lint
npm run build
```

Expected: both commands pass.

- [ ] **Step 6: Commit frontend update**

```bash
git add apps/web/src/lib/types.ts apps/web/src/lib/api.ts apps/web/src/app/api/knowledge/documents/route.ts apps/web/src/components/knowledge-manager.tsx apps/web/src/components/agent-chat.tsx apps/web/src/app/globals.css
git commit -m "feat: add knowledge manager UI"
```

---

### Task 4: Documentation And Final Verification

**Files:**
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Modify: `docs/demo-script.md`
- Modify: `docs/evaluation.md`

- [ ] **Step 1: Update docs**

Document:

- Knowledge ingestion endpoints
- Frontend knowledge manager
- Eval ingestion case
- Production upgrade path from local in-memory service to pgvector persistence

- [ ] **Step 2: Run full verification**

Run:

```bash
cd /Users/lei/cursor/zhi_neng_v2/apps/api
.venv/bin/pytest app/tests -v
.venv/bin/ruff check app

cd /Users/lei/cursor/zhi_neng_v2/apps/web
npm run lint
npm run build

cd /Users/lei/cursor/zhi_neng_v2
apps/api/.venv/bin/python evals/run_eval.py
git status --short
```

Expected:

- backend tests pass
- ruff passes
- frontend lint passes
- frontend build passes
- eval reports `4/4`
- git status has only intended doc changes before commit

- [ ] **Step 3: Commit docs**

```bash
git add README.md docs/architecture.md docs/demo-script.md docs/evaluation.md
git commit -m "docs: document knowledge ingestion phase"
```

---

## Self-Review

**Spec coverage:** This plan covers document ingestion, document listing, shared index rebuilds, LlamaIndex multi-document querying, frontend management UI, eval coverage, and documentation.

**Placeholder scan:** No placeholder markers or undefined implementation task remains.

**Type consistency:** The backend and frontend both use `document_id`, `filename`, `status`, `chunk_count`, and `created_at`. The query citation fields remain `document_name`, `chunk_id`, and `quote`.
