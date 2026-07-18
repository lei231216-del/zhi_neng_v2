from fastapi import APIRouter
from pydantic import BaseModel

from app.services.todo_service import build_create_todo_result


router = APIRouter(prefix="/todos", tags=["todos"])


class CreateTodoRequest(BaseModel):
    title: str
    description: str
    assignee_name: str | None = None


@router.post("")
def create_todo(request: CreateTodoRequest) -> dict[str, object]:
    return build_create_todo_result(request.title, request.description, request.assignee_name)
