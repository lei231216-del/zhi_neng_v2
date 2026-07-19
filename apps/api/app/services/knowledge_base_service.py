from dataclasses import dataclass

from pydantic import BaseModel

from app.domain.documents import KnowledgeDocument
from app.repositories.documents import delete_all_documents, list_documents, upsert_document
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
    ),
    PolicyDocument(
        document_name="采购制度.pdf",
        text=(
            "采购金额低于10000元时，由部门负责人审批。\n"
            "采购金额10000元至50000元时，需要部门负责人和财务审批。\n"
            "采购金额超过50000元时，需要部门负责人、财务、采购和总经理审批。\n"
            "采购申请确认前需要提供供应商和报价材料。"
        ),
    ),
    PolicyDocument(
        document_name="预算制度.pdf",
        text=(
            "部门预算内采购需要说明业务用途，并关联部门预算科目。\n"
            "超过预算或预算科目不明确的采购，需要财务复核后才能提交审批。"
        ),
    ),
    PolicyDocument(
        document_name="IT设备采购制度.pdf",
        text=(
            "笔记本电脑、服务器、显示器等IT设备采购需要采购专员复核。\n"
            "IT设备到货后需要完成资产登记，并关联使用部门和使用人。"
        ),
    ),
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
        self._index = LlamaPolicyIndex()
        self.reset_to_seed_documents()

    def reset_to_seed_documents(self) -> None:
        delete_all_documents()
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
        stored_document = upsert_document(
            document_id=document_id,
            filename=clean_filename,
            text=clean_text,
            chunk_count=_count_chunks(clean_text),
        )
        self._rebuild_index()
        return self._summarize(stored_document)

    def list_documents(self) -> list[KnowledgeDocumentSummary]:
        return [self._summarize(document) for document in list_documents()]

    def query(self, question: str) -> RagAnswer:
        return self._index.query(question)

    def _rebuild_index(self) -> None:
        self._index.build_from_documents(
            [
                PolicyDocument(document_name=document.filename, text=document.text)
                for document in list_documents()
            ]
        )

    def _summarize(self, document: KnowledgeDocument | StoredKnowledgeDocument) -> KnowledgeDocumentSummary:
        return KnowledgeDocumentSummary(
            document_id=document.document_id,
            filename=document.filename,
            status="indexed",
            chunk_count=_count_chunks(document.text),
            created_at=document.created_at.isoformat()
            if hasattr(document.created_at, "isoformat")
            else document.created_at,
        )


def _count_chunks(text: str) -> int:
    return len([chunk for chunk in text.splitlines() if chunk.strip()])


knowledge_base = KnowledgeBaseService()
