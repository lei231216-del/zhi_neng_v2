from datetime import datetime, timezone
from enum import StrEnum

from pydantic import BaseModel, Field as PydanticField
from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from app.services.rag_service import Citation


class WorkflowType(StrEnum):
    PROCUREMENT_REQUEST = "procurement_request"
    REIMBURSEMENT_REQUEST = "reimbursement_request"


class ComplianceSeverity(StrEnum):
    PASS = "pass"
    WARNING = "warning"
    BLOCK = "block"


class ApprovalRole(StrEnum):
    DEPARTMENT_MANAGER = "department_manager"
    FINANCE_REVIEWER = "finance_reviewer"
    PROCUREMENT_REVIEWER = "procurement_reviewer"
    GENERAL_MANAGER = "general_manager"


class ProcurementRequestDraft(BaseModel):
    item_name: str | None = None
    quantity: int | None = None
    estimated_amount: int | None = None
    department: str | None = None
    business_purpose: str | None = None
    vendor: str | None = None
    quote: str | None = None
    requested_by: str
    missing_fields: list[str] = PydanticField(default_factory=list)


class ComplianceCheckResult(BaseModel):
    rule_id: str
    severity: ComplianceSeverity
    message: str
    evidence: list[str] = PydanticField(default_factory=list)
    required_fields: list[str] = PydanticField(default_factory=list)
    suggested_next_step: str


class ApprovalStep(BaseModel):
    role: ApprovalRole
    reason: str
    approver_id: int | None = None
    approver_name: str | None = None


class ProcurementRequest(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    request_id: str = Field(index=True, unique=True)
    requester_user_id: int = Field(foreign_key="user.id")
    requested_by: str
    department_id: int | None = Field(default=None, foreign_key="department.id")
    item_name: str
    quantity: int
    estimated_amount: int
    department: str
    business_purpose: str
    vendor: str
    quote: str
    status: str = Field(default="submitted_for_approval", index=True)
    approval_chain: list[dict] = Field(sa_column=Column(JSON))
    compliance_results: list[dict] = Field(sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WorkflowAnalysisResult(BaseModel):
    workflow_id: str
    workflow_type: WorkflowType
    session_id: str
    user_id: int
    draft: ProcurementRequestDraft
    rag_answer: dict[str, object]
    citations: list[Citation]
    compliance_results: list[ComplianceCheckResult]
    approval_chain: list[ApprovalStep]
    proposed_actions: list[dict[str, object]]
    trace: list[dict[str, object]]
    audit_events: list[dict[str, object]]
