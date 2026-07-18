from fastapi import APIRouter

from app.repositories.users import list_demo_departments, list_demo_users


router = APIRouter(prefix="/organization", tags=["organization"])


@router.get("/snapshot")
def organization_snapshot() -> dict[str, list[dict[str, object]]]:
    return {
        "departments": list_demo_departments(),
        "users": list_demo_users(),
    }
