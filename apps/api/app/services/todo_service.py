from sqlmodel import Session

from app.core.database import create_db_and_tables, engine
from app.domain.todos import Todo
from app.repositories.users import ensure_demo_user_exists, get_demo_user_by_display_name


def build_create_todo_result(
    title: str,
    description: str,
    assignee_name: str | None,
    creator_id: int = 1,
) -> dict[str, object]:
    create_db_and_tables()
    ensure_demo_user_exists(creator_id)
    assignee = (
        get_demo_user_by_display_name(assignee_name)
        if assignee_name is not None
        else None
    )
    assignee_id = int(assignee["id"]) if assignee is not None else None
    if assignee_id is not None:
        ensure_demo_user_exists(assignee_id)

    with Session(engine) as session:
        todo = Todo(
            title=title,
            description=description,
            creator_id=creator_id,
            assignee_id=assignee_id,
        )
        session.add(todo)
        session.commit()
        session.refresh(todo)

    return {
        "id": todo.id,
        "title": title,
        "description": description,
        "creator_id": creator_id,
        "assignee_id": assignee_id,
        "assignee_name": assignee_name,
        "status": todo.status,
    }
