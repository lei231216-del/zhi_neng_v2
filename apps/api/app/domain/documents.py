from datetime import datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    INDEXED = "indexed"
    FAILED = "failed"


class KnowledgeDocument(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    filename: str
    storage_path: str
    status: DocumentStatus = DocumentStatus.UPLOADED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
