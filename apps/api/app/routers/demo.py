from fastapi import APIRouter

from app.services.demo_seed_service import seed_demo_workspace


router = APIRouter(prefix="/demo", tags=["demo"])


@router.post("/seed")
def seed_demo() -> dict[str, object]:
    return seed_demo_workspace()
