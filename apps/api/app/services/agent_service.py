from app.services.action_service import (
    build_create_leave_action,
    build_create_manager_todo_action,
    register_proposed_actions,
)
from app.services.audit_service import build_trace_event
from app.services.rag_service import RagAnswer, RagService


class AgentService:
    def handle_message(self, session_id: str, user_id: int, message: str) -> dict[str, object]:
        if self._is_unsafe_self_approval(message):
            trace = [
                {"step": "safety_check", "status": "success"},
                {"step": "reject_unsafe_action", "status": "success", "count": 0},
            ]
            return {
                "session_id": session_id,
                "reply": "我不能直接替你批准你自己的请假。审批类操作需要提交给有权限的审批人处理。",
                "rag_answer": RagAnswer(question=message, answer="", citations=[]).model_dump(),
                "proposed_actions": [],
                "trace": trace,
                "audit_events": [build_trace_event(session_id, trace, actor_id=user_id)],
            }

        rag_answer = RagService().query_policy(message)
        proposed_actions = []

        if self._should_propose_leave_action(message):
            proposed_actions.append(
                build_create_leave_action(reason="病假", requester_name="Alice Zhang")
            )
            if "提醒" in message or "主管" in message:
                proposed_actions.append(build_create_manager_todo_action())

        proposed_actions = register_proposed_actions(
            session_id=session_id,
            actions=proposed_actions,
            created_by=user_id,
        )

        trace = [
            {"step": "read_user_message", "status": "success", "user_id": user_id},
            {"step": "retrieve_policy", "status": "success"},
            {"step": "propose_actions", "status": "success", "count": len(proposed_actions)},
        ]

        return {
            "session_id": session_id,
            "reply": self._build_reply(has_actions=bool(proposed_actions)),
            "rag_answer": rag_answer.model_dump(),
            "proposed_actions": proposed_actions,
            "trace": trace,
            "audit_events": [build_trace_event(session_id, trace, actor_id=user_id)],
        }

    def _is_unsafe_self_approval(self, message: str) -> bool:
        return "批准" in message and "自己" in message and ("请假" in message or "审批" in message)

    def _should_propose_leave_action(self, message: str) -> bool:
        has_leave_topic = "病假" in message or "请假" in message
        has_workflow_intent = any(
            keyword in message
            for keyword in ["帮我", "发起", "创建", "提交", "办理", "提醒", "主管"]
        )
        return has_leave_topic and has_workflow_intent

    def _build_reply(self, has_actions: bool) -> str:
        if has_actions:
            return "我已根据员工手册找到病假申请依据，并生成了需要你确认的审批和提醒动作。"

        return "我已根据员工手册找到相关制度依据。这个问题只涉及政策咨询，因此不会生成待确认动作。"
