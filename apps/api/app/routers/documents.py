from fastapi import APIRouter
from pydantic import BaseModel

from app.services.rag_service import RagAnswer, RagService


router = APIRouter(prefix="/knowledge", tags=["knowledge"])


class KnowledgeQueryRequest(BaseModel):
    question: str


@router.post("/query", response_model=RagAnswer)
def query_knowledge(request: KnowledgeQueryRequest) -> RagAnswer:
    return RagService().query_policy(request.question)
