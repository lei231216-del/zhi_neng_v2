from app.core.database import reset_database
from app.services.knowledge_base_service import KnowledgeBaseService


def setup_function() -> None:
    reset_database()


def test_procurement_policy_is_seeded_and_retrieved_with_citation():
    knowledge_base = KnowledgeBaseService()

    answer = knowledge_base.query("MacBook Pro 预算 6 万采购需要哪些审批？")

    assert answer.citations
    assert answer.citations[0].document_name in {"采购制度.pdf", "预算制度.pdf", "IT设备采购制度.pdf"}
    assert any("采购" in citation.quote or "预算" in citation.quote for citation in answer.citations)
