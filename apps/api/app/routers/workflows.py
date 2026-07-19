from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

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
