from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.knowledge_base_service import KnowledgeDocumentSummary, knowledge_base
from app.services.rag_service import RagAnswer, RagService


router = APIRouter(prefix="/knowledge", tags=["knowledge"])


class KnowledgeQueryRequest(BaseModel):
    question: str


class KnowledgeIngestRequest(BaseModel):
    filename: str
    text: str


@router.post("/query", response_model=RagAnswer)
def query_knowledge(request: KnowledgeQueryRequest) -> RagAnswer:
    return RagService().query_policy(request.question)


@router.post("/documents", response_model=KnowledgeDocumentSummary)
def ingest_document(request: KnowledgeIngestRequest) -> KnowledgeDocumentSummary:
    try:
        return knowledge_base.ingest_text_document(request.filename, request.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/documents", response_model=list[KnowledgeDocumentSummary])
def list_documents() -> list[KnowledgeDocumentSummary]:
    return knowledge_base.list_documents()
