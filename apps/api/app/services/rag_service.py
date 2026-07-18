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
        return build_answer_from_nodes(
            question=question,
            text="根据员工手册，病假需要提交请假审批，说明病假原因，并等待主管审批。",
            citations=[
                Citation(
                    document_name="员工手册.pdf",
                    chunk_id="employee-handbook-001",
                    quote="病假需要提交请假审批，说明病假原因。",
                )
            ],
        )
