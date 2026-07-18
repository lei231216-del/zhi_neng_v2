def build_create_leave_action(reason: str, requester_name: str) -> dict[str, object]:
    return {
        "action_type": "create_leave_approval",
        "summary": f"为 {requester_name} 创建病假审批",
        "payload": {
            "requester_name": requester_name,
            "reason": reason,
            "start_at": "2026-07-19T14:00:00+08:00",
            "end_at": "2026-07-19T18:00:00+08:00",
        },
        "requires_confirmation": True,
    }


def build_create_manager_todo_action() -> dict[str, object]:
    return {
        "action_type": "create_todo",
        "summary": "提醒主管审批病假申请",
        "payload": {
            "title": "审批 Alice Zhang 的病假申请",
            "description": "请确认病假时间和原因后完成审批。",
            "assignee_name": "Bob Li",
        },
        "requires_confirmation": True,
    }
