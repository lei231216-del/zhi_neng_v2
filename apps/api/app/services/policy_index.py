import re
from dataclasses import dataclass

from llama_index.core import Document, Settings, VectorStoreIndex
from llama_index.core.embeddings import MockEmbedding
from llama_index.core.llms import MockLLM

from app.services.rag_service import Citation, RagAnswer


POLICY_TERM_WEIGHTS = {
    "采购": 50,
    "预算": 36,
    "金额": 24,
    "供应商": 22,
    "报价": 22,
    "MacBook": 28,
    "电脑": 28,
    "笔记本": 28,
    "IT": 28,
    "设备": 20,
    "总经理": 18,
    "财务": 18,
    "病假": 40,
    "年假": 40,
    "远程办公": 40,
    "请假": 12,
    "申请": 8,
    "审批": 6,
    "主管": 4,
    "提交": 4,
    "提醒": 4,
}

HIGH_AMOUNT_PROCUREMENT_THRESHOLD = 50_000
HIGH_AMOUNT_PROCUREMENT_BONUS = 120
PROCUREMENT_INTENT_TERMS = ("采购", "购买", "供应商", "报价", "MacBook", "电脑", "笔记本", "IT", "设备")


@dataclass(frozen=True)
class PolicyDocument:
    document_name: str
    text: str


class LlamaPolicyIndex:
    def __init__(self) -> None:
        Settings.embed_model = MockEmbedding(embed_dim=384)
        Settings.llm = MockLLM()
        self._index: VectorStoreIndex | None = None
        self._document_count = 0

    def build_from_text(self, document_name: str, text: str) -> None:
        self.build_from_documents([PolicyDocument(document_name=document_name, text=text)])

    def build_from_documents(self, documents: list[PolicyDocument]) -> None:
        llama_documents = []
        for document in documents:
            chunks = [chunk.strip() for chunk in document.text.splitlines() if chunk.strip()]
            for index, chunk in enumerate(chunks, start=1):
                llama_documents.append(
                    Document(
                        text=chunk,
                        metadata={
                            "document_name": document.document_name,
                            "chunk_id": f"{document.document_name}:chunk-{index}",
                        },
                    )
                )

        if not llama_documents:
            self._index = None
            self._document_count = 0
            return

        self._document_count = len(llama_documents)
        self._index = VectorStoreIndex.from_documents(llama_documents)

    def query(self, question: str) -> RagAnswer:
        if self._index is None:
            return RagAnswer(question=question, answer="知识库尚未建立。", citations=[])

        retriever = self._index.as_retriever(similarity_top_k=max(1, self._document_count))
        nodes = retriever.retrieve(question)
        ranked_nodes = sorted(
            nodes,
            key=lambda node_with_score: _lexical_score(
                question,
                node_with_score.node.get_content(),
            ),
            reverse=True,
        )
        citations = []

        for node_with_score in ranked_nodes:
            node = node_with_score.node
            quote = node.get_content().strip()
            citations.append(
                Citation(
                    document_name=str(node.metadata.get("document_name", "unknown")),
                    chunk_id=str(node.metadata.get("chunk_id", node.node_id)),
                    quote=quote,
                )
            )

        if not citations:
            return RagAnswer(question=question, answer="没有检索到相关制度。", citations=[])

        answer = f"根据{citations[0].document_name}，{citations[0].quote}"
        return RagAnswer(question=question, answer=answer, citations=citations)


def _lexical_score(question: str, content: str) -> int:
    normalized_question = question.casefold()
    normalized_content = content.casefold()
    score = sum(
        weight
        for term, weight in POLICY_TERM_WEIGHTS.items()
        if term.casefold() in normalized_question and term.casefold() in normalized_content
    )
    score += _high_amount_procurement_bonus(question, content)
    score += sum(1 for char in set(question) if _is_cjk(char) and char in content)
    return score


def _high_amount_procurement_bonus(question: str, content: str) -> int:
    if not _has_procurement_intent(question):
        return 0

    if not any(amount > HIGH_AMOUNT_PROCUREMENT_THRESHOLD for amount in _amounts_in_yuan(question)):
        return 0

    if "采购" not in content or "审批" not in content:
        return 0

    high_amount_markers = ("超过50000元", "超过5万元", "总经理")
    if any(marker in content for marker in high_amount_markers):
        return HIGH_AMOUNT_PROCUREMENT_BONUS

    return 0


def _has_procurement_intent(question: str) -> bool:
    normalized_question = question.casefold()
    return any(term.casefold() in normalized_question for term in PROCUREMENT_INTENT_TERMS)


def _amounts_in_yuan(question: str) -> list[float]:
    amounts = [
        float(match.group("amount")) * 10_000
        for match in re.finditer(r"(?P<amount>\d+(?:\.\d+)?)\s*万", question)
    ]
    amounts.extend(
        float(match.group().replace(",", ""))
        for match in re.finditer(r"\d+(?:,\d{3})*(?:\.\d+)?", question)
    )
    return amounts


def _is_cjk(char: str) -> bool:
    return "\u4e00" <= char <= "\u9fff"
