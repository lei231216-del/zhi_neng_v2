from sqlmodel import Session

from app.core.database import create_db_and_tables, engine
from app.domain.organization import Department
from app.domain.users import User, UserRole


DEMO_DEPARTMENTS: list[dict[str, object]] = [
    {"id": 1, "name": "Product Engineering", "parent_id": None, "leader_id": 1},
    {"id": 2, "name": "People Operations", "parent_id": None, "leader_id": 3},
]

DEMO_USERS: list[dict[str, object]] = [
    {
        "id": 1,
        "username": "alice",
        "display_name": "Alice Zhang",
        "role": "manager",
        "department_id": 1,
    },
    {
        "id": 2,
        "username": "bob",
        "display_name": "Bob Li",
        "role": "employee",
        "department_id": 1,
    },
    {
        "id": 3,
        "username": "carol",
        "display_name": "Carol Wang",
        "role": "manager",
        "department_id": 2,
    },
]


def get_demo_user(username: str) -> dict[str, object]:
    for user in DEMO_USERS:
        if user["username"] == username:
            return dict(user)

    return {
        "id": 999,
        "username": username,
        "display_name": username,
        "role": "employee",
        "department_id": None,
    }


def get_demo_user_by_id(user_id: int) -> dict[str, object] | None:
    for user in DEMO_USERS:
        if user["id"] == user_id:
            return dict(user)

    return None


def list_demo_users() -> list[dict[str, object]]:
    return [dict(user) for user in DEMO_USERS]


def list_demo_departments() -> list[dict[str, object]]:
    return [dict(department) for department in DEMO_DEPARTMENTS]


def ensure_demo_user_exists(user_id: int) -> None:
    user = get_demo_user_by_id(user_id) or {
        "id": user_id,
        "username": f"user-{user_id}",
        "display_name": f"User {user_id}",
        "role": "employee",
        "department_id": None,
    }
    create_db_and_tables()

    with Session(engine) as session:
        if session.get(User, user_id) is not None:
            return

        department_id = user["department_id"]
        if department_id is not None:
            _ensure_department_exists(session, int(department_id))

        session.add(
            User(
                id=int(user["id"]),
                username=str(user["username"]),
                display_name=str(user["display_name"]),
                password_hash="demo",
                role=UserRole(str(user["role"])),
                department_id=int(department_id) if department_id is not None else None,
            )
        )
        session.commit()


def _ensure_department_exists(session: Session, department_id: int) -> None:
    if session.get(Department, department_id) is not None:
        return

    department = next(
        department
        for department in DEMO_DEPARTMENTS
        if int(department["id"]) == department_id
    )
    session.add(
        Department(
            id=int(department["id"]),
            name=str(department["name"]),
            parent_id=(
                int(department["parent_id"])
                if department["parent_id"] is not None
                else None
            ),
            leader_id=None,
        )
    )
    session.flush()
