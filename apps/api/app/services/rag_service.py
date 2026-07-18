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
    def __init__(self) -> None:
        from app.services.policy_index import LlamaPolicyIndex

        self._policy_index = LlamaPolicyIndex()
        self._policy_index.build_from_text(
            document_name="员工手册.pdf",
            text=(
                "病假需要提交请假审批，说明病假原因，并等待主管审批。\n"
                "年假申请需要提前两个工作日提交，并确认项目交接人。\n"
                "远程办公需要同步直属主管，并在日程中标注在线时间。"
            ),
        )

    def query_policy(self, question: str) -> RagAnswer:
        return self._policy_index.query(question)
