from fastapi import APIRouter
from pydantic import BaseModel

from app.services.approval_service import build_leave_approval_result


router = APIRouter(prefix="/approvals", tags=["approvals"])


class CreateLeaveApprovalRequest(BaseModel):
    requester_name: str
    reason: str
    start_at: str | None = None
    end_at: str | None = None


@router.post("/leave")
def create_leave_approval(request: CreateLeaveApprovalRequest) -> dict[str, object]:
    return build_leave_approval_result(
        request.requester_name,
        request.reason,
        request.start_at,
        request.end_at,
    )
