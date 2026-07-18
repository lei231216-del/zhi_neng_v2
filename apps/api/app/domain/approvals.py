from datetime import datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel


class ApprovalType(StrEnum):
    LEAVE = "leave"
    PUNCH_CORRECTION = "punch_correction"
    GO_OUT = "go_out"


class ApprovalStatus(StrEnum):
    WAITING = "waiting"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELED = "canceled"


class Approval(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    requester_id: int = Field(foreign_key="user.id")
    approver_id: int | None = Field(default=None, foreign_key="user.id")
    approval_type: ApprovalType
    title: str
    reason: str
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: ApprovalStatus = ApprovalStatus.WAITING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
