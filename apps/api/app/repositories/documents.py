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
