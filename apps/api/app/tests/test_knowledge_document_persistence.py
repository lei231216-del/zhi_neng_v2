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
