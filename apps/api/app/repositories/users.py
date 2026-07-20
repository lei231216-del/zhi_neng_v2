from sqlmodel import Session

from app.core.database import create_db_and_tables, engine
from app.domain.organization import Department
from app.domain.users import User, UserRole


DEMO_DEPARTMENTS: list[dict[str, object]] = [
    {"id": 1, "name": "Product Engineering", "parent_id": None, "leader_id": 4},
    {"id": 2, "name": "People Operations", "parent_id": None, "leader_id": 3},
    {"id": 3, "name": "Finance", "parent_id": None, "leader_id": 5},
    {"id": 4, "name": "Procurement", "parent_id": None, "leader_id": 6},
    {"id": 5, "name": "Executive Office", "parent_id": None, "leader_id": 7},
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
    {
        "id": 4,
        "username": "frank",
        "display_name": "Frank Chen",
        "role": "manager",
        "department_id": 1,
    },
    {
        "id": 5,
        "username": "fiona",
        "display_name": "Fiona Liu",
        "role": "manager",
        "department_id": 3,
    },
    {
        "id": 6,
        "username": "peter",
        "display_name": "Peter Zhao",
        "role": "manager",
        "department_id": 4,
    },
    {
        "id": 7,
        "username": "grace",
        "display_name": "Grace Hu",
        "role": "admin",
        "department_id": 5,
    },
]

APPROVER_USER_IDS_BY_ROLE = {
    "finance_reviewer": 5,
    "procurement_reviewer": 6,
    "general_manager": 7,
}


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


def get_demo_user_by_display_name(display_name: str) -> dict[str, object] | None:
    normalized_name = display_name.strip().lower()
    for user in DEMO_USERS:
        if str(user["display_name"]).strip().lower() == normalized_name:
            return dict(user)

    return None


def get_demo_department_by_id(department_id: int) -> dict[str, object] | None:
    for department in DEMO_DEPARTMENTS:
        if department["id"] == department_id:
            return dict(department)

    return None


def resolve_demo_approver_for_role(
    role: str,
    requester_user_id: int,
    department_id: int | None,
) -> dict[str, object] | None:
    if role == "department_manager":
        return _resolve_department_manager(requester_user_id, department_id)

    approver_user_id = APPROVER_USER_IDS_BY_ROLE.get(role)
    if approver_user_id is None:
        return None
    return get_demo_user_by_id(approver_user_id)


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


def ensure_demo_users_exist(user_ids: list[int]) -> None:
    for user_id in user_ids:
        ensure_demo_user_exists(user_id)


def _resolve_department_manager(
    requester_user_id: int,
    department_id: int | None,
) -> dict[str, object] | None:
    if department_id is not None:
        department = get_demo_department_by_id(department_id)
        if department is not None and department["leader_id"] != requester_user_id:
            leader_id = department["leader_id"]
            if leader_id is not None:
                return get_demo_user_by_id(int(leader_id))

        for user in DEMO_USERS:
            if (
                user["department_id"] == department_id
                and user["id"] != requester_user_id
                and user["role"] == "manager"
            ):
                return dict(user)

    for user in DEMO_USERS:
        if user["id"] != requester_user_id and user["role"] == "manager":
            return dict(user)

    return None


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
