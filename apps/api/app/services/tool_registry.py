from collections.abc import Callable
from dataclasses import dataclass

from app.services.approval_service import build_leave_approval_result
from app.services.procurement_service import build_procurement_request_result
from app.services.todo_service import build_create_todo_result


ToolExecutor = Callable[[dict[str, object]], dict[str, object]]


@dataclass(frozen=True)
class ToolDefinition:
    tool_id: str
    label: str
    description: str
    required_fields: list[str]
    requires_confirmation: bool
    risk_level: str
    executor: ToolExecutor


def list_registered_tools() -> list[dict[str, object]]:
    return [
        {
            "tool_id": tool.tool_id,
            "label": tool.label,
            "description": tool.description,
            "required_fields": tool.required_fields,
            "requires_confirmation": tool.requires_confirmation,
            "risk_level": tool.risk_level,
        }
        for tool in _TOOLS.values()
    ]


def execute_registered_tool(action: dict[str, object]) -> dict[str, object]:
    action_type = str(action["action_type"])
    tool = _TOOLS.get(action_type)
    if tool is None:
        raise ValueError(f"Unsupported action type: {action_type}")
    return tool.executor(action)


def _execute_leave_approval(action: dict[str, object]) -> dict[str, object]:
    payload = _action_payload(action)
    return build_leave_approval_result(
        requester_name=str(payload["requester_name"]),
        reason=str(payload["reason"]),
        start_at=str(payload["start_at"]),
        end_at=str(payload["end_at"]),
    )


def _execute_todo(action: dict[str, object]) -> dict[str, object]:
    payload = _action_payload(action)
    return build_create_todo_result(
        title=str(payload["title"]),
        description=str(payload["description"]),
        assignee_name=str(payload["assignee_name"]),
    )


def _execute_procurement_request(action: dict[str, object]) -> dict[str, object]:
    payload = _action_payload(action)
    return build_procurement_request_result(
        {
            **payload,
            "action_id": action["action_id"],
            "created_by": action.get("created_by"),
        }
    )


def _action_payload(action: dict[str, object]) -> dict[str, object]:
    payload = action["payload"]
    if not isinstance(payload, dict):
        raise ValueError("Action payload must be an object")
    return payload


_TOOLS = {
    "create_leave_approval": ToolDefinition(
        tool_id="create_leave_approval",
        label="Leave approval",
        description="Create a leave approval request for manager review.",
        required_fields=["requester_name", "reason", "start_at", "end_at"],
        requires_confirmation=True,
        risk_level="medium",
        executor=_execute_leave_approval,
    ),
    "create_todo": ToolDefinition(
        tool_id="create_todo",
        label="Manager todo",
        description="Create a follow-up todo for another office user.",
        required_fields=["title", "description", "assignee_name"],
        requires_confirmation=True,
        risk_level="medium",
        executor=_execute_todo,
    ),
    "create_procurement_request": ToolDefinition(
        tool_id="create_procurement_request",
        label="Procurement request",
        description="Submit a procurement request draft into approval after safety gates pass.",
        required_fields=[
            "draft.item_name",
            "draft.quantity",
            "draft.estimated_amount",
            "draft.department",
            "draft.business_purpose",
            "draft.vendor",
            "draft.quote",
        ],
        requires_confirmation=True,
        risk_level="high",
        executor=_execute_procurement_request,
    ),
}
