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
