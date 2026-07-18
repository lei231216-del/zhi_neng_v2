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
        from app.services.knowledge_base_service import knowledge_base

        return knowledge_base.query(question)
