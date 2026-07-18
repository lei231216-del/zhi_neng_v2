from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.auth_service import build_demo_login_response


router = APIRouter(prefix="/auth", tags=["auth"])


class DemoLoginRequest(BaseModel):
    username: str = Field(min_length=1)


@router.post("/demo-login")
def demo_login(request: DemoLoginRequest) -> dict[str, object]:
    return build_demo_login_response(request.username)
