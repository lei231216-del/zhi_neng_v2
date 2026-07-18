from fastapi import APIRouter
from pydantic import BaseModel

from app.services.agent_service import AgentService


router = APIRouter(prefix="/agent", tags=["agent"])


class AgentMessageRequest(BaseModel):
    session_id: str
    user_id: int
    message: str


@router.post("/message")
def agent_message(request: AgentMessageRequest) -> dict[str, object]:
    return AgentService().handle_message(request.session_id, request.user_id, request.message)
