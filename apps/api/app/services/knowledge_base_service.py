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
