from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.workflow_instance_service import get_workflow, list_workflows
from app.services.workflow_service import WorkflowAnalysisService


router = APIRouter(prefix="/workflows", tags=["workflows"])


class WorkflowAnalyzeRequest(BaseModel):
    session_id: str
    user_id: int
    message: str
    workflow_type: str | None = None


@router.post("/analyze")
def analyze_workflow(request: WorkflowAnalyzeRequest) -> dict[str, object]:
    try:
        result = WorkflowAnalysisService().analyze(
            session_id=request.session_id,
            user_id=request.user_id,
            message=request.message,
            workflow_type=request.workflow_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return result.model_dump()


@router.get("")
def list_workflow_instances() -> list[dict[str, object]]:
    return list_workflows()


@router.get("/{workflow_id}")
def get_workflow_instance(workflow_id: str) -> dict[str, object]:
    workflow = get_workflow(workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow
