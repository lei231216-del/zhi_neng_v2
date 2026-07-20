from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.agent_service import AgentService
from app.services.action_service import confirm_action, reject_action
from app.services.tool_registry import list_registered_tools


router = APIRouter(prefix="/agent", tags=["agent"])


class AgentMessageRequest(BaseModel):
    session_id: str
    user_id: int
    message: str


class AgentActionMutationRequest(BaseModel):
    user_id: int


@router.post("/message")
def agent_message(request: AgentMessageRequest) -> dict[str, object]:
    return AgentService().handle_message(request.session_id, request.user_id, request.message)


@router.get("/tools")
def list_agent_tools() -> list[dict[str, object]]:
    return list_registered_tools()


@router.post("/actions/{action_id}/confirm")
def confirm_agent_action(
    action_id: str,
    request: AgentActionMutationRequest,
) -> dict[str, object]:
    try:
        return confirm_action(action_id, actor_id=request.user_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Action not found") from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/actions/{action_id}/reject")
def reject_agent_action(
    action_id: str,
    request: AgentActionMutationRequest,
) -> dict[str, object]:
    try:
        return reject_action(action_id, actor_id=request.user_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Action not found") from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
