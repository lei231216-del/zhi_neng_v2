from app.core.security import create_access_token
from app.repositories.users import get_demo_user


def build_demo_login_response(username: str) -> dict[str, object]:
    user = get_demo_user(username)
    return {
        "access_token": create_access_token(username),
        "token_type": "bearer",
        "user": user,
    }
