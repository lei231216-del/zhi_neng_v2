from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class AgentActionType(StrEnum):
    CREATE_TODO = "create_todo"
    CREATE_LEAVE_APPROVAL = "create_leave_approval"
    CREATE_PROCUREMENT_REQUEST = "create_procurement_request"


class AgentActionStatus(StrEnum):
    PROPOSED = "proposed"
    CONFIRMED = "confirmed"
    EXECUTED = "executed"
    REJECTED = "rejected"
    BLOCKED = "blocked"
    FAILED = "failed"


class AgentAction(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    action_id: str = Field(default="", index=True, unique=True)
    session_id: str = Field(index=True)
    action_type: AgentActionType
    summary: str
    payload: dict = Field(sa_column=Column(JSON))
    requires_confirmation: bool = True
    status: AgentActionStatus = AgentActionStatus.PROPOSED
    execution_result: dict | None = Field(default=None, sa_column=Column(JSON))
    created_by: int | None = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
