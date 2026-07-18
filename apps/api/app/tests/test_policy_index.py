from app.services.policy_index import LlamaPolicyIndex


def test_policy_index_retrieves_cited_chunk():
    index = LlamaPolicyIndex()
    index.build_from_text(
        document_name="员工手册.pdf",
        text="病假需要提交请假审批，说明病假原因，并等待主管审批。",
    )

    answer = index.query("病假怎么申请？")

    assert answer.citations
    assert answer.citations[0].document_name == "员工手册.pdf"
    assert "病假" in answer.citations[0].quote


def test_policy_index_prefers_matching_policy_section():
    index = LlamaPolicyIndex()
    index.build_from_text(
        document_name="员工手册.pdf",
        text=(
            "病假需要提交请假审批，说明病假原因，并等待主管审批。\n"
            "年假申请需要提前两个工作日提交，并确认项目交接人。\n"
            "远程办公需要同步直属主管，并在日程中标注在线时间。"
        ),
    )

    answer = index.query("年假怎么申请？")

    assert answer.citations
    assert answer.citations[0].chunk_id == "员工手册.pdf:chunk-2"
    assert "年假" in answer.citations[0].quote
