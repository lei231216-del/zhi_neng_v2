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


def list_demo_users() -> list[dict[str, object]]:
    return [dict(user) for user in DEMO_USERS]


def list_demo_departments() -> list[dict[str, object]]:
    return [dict(department) for department in DEMO_DEPARTMENTS]
