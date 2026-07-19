from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class WorkflowInstanceStatus(StrEnum):
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    EXECUTED = "executed"
    REJECTED = "rejected"
    BLOCKED = "blocked"


class WorkflowInstance(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    workflow_id: str = Field(index=True, unique=True)
    session_id: str = Field(index=True)
    user_id: int = Field(index=True)
    workflow_type: str = Field(index=True)
    status: WorkflowInstanceStatus = Field(index=True)
    title: str
    summary: str
    draft: dict = Field(sa_column=Column(JSON))
    rag_answer: dict = Field(sa_column=Column(JSON))
    citations: list[dict] = Field(sa_column=Column(JSON))
    compliance_results: list[dict] = Field(sa_column=Column(JSON))
    approval_chain: list[dict] = Field(sa_column=Column(JSON))
    proposed_action_ids: list[str] = Field(sa_column=Column(JSON))
    trace: list[dict] = Field(sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

