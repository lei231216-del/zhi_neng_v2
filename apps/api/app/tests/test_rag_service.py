from fastapi.testclient import TestClient

from app.main import app
from app.services.rag_service import Citation, RagAnswer, build_answer_from_nodes


def test_build_answer_from_nodes_keeps_citations():
    answer = build_answer_from_nodes(
        question="病假怎么申请？",
        text="根据员工手册，病假需要提交请假审批并附上病假原因。",
        citations=[
            Citation(
                document_name="员工手册.pdf",
                chunk_id="chunk-1",
                quote="病假需要提交请假审批",
            )
        ],
    )

    assert isinstance(answer, RagAnswer)
    assert answer.citations[0].document_name == "员工手册.pdf"
    assert "病假" in answer.answer


def test_query_knowledge_route_returns_citations():
    client = TestClient(app)
    response = client.post("/knowledge/query", json={"question": "病假怎么申请？"})

    assert response.status_code == 200
    body = response.json()
    assert body["citations"][0]["document_name"] == "员工手册.pdf"
    assert "病假" in body["answer"]


def test_rag_service_uses_policy_index_citations():
    client = TestClient(app)
    response = client.post("/knowledge/query", json={"question": "年假怎么申请？"})

    assert response.status_code == 200
    body = response.json()
    assert body["citations"]
    assert body["citations"][0]["chunk_id"].startswith("员工手册.pdf:")
