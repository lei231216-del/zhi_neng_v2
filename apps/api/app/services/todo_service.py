def build_create_todo_result(
    title: str,
    description: str,
    assignee_name: str | None,
) -> dict[str, object]:
    return {
        "id": 1001,
        "title": title,
        "description": description,
        "assignee_name": assignee_name,
        "status": "pending",
    }
