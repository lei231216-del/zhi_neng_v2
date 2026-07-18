from app.domain.agent import AgentAction, AgentActionStatus, AgentActionType
from app.domain.approvals import Approval, ApprovalStatus, ApprovalType
from app.domain.todos import Todo, TodoStatus


def test_todo_defaults_to_pending():
    todo = Todo(title="Prepare weekly report", description="Collect metrics", creator_id=1)
    assert todo.status == TodoStatus.PENDING


def test_leave_approval_defaults_to_waiting():
    approval = Approval(
        requester_id=1,
        approval_type=ApprovalType.LEAVE,
        title="Sick leave",
        reason="Fever",
    )
    assert approval.status == ApprovalStatus.WAITING


def test_agent_action_defaults_to_proposed():
    action = AgentAction(
        session_id="session-1",
        action_type=AgentActionType.CREATE_TODO,
        summary="Create todo for manager",
        payload={"title": "Review leave request"},
    )
    assert action.status == AgentActionStatus.PROPOSED
