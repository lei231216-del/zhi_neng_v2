from datetime import datetime, timezone
from enum import StrEnum

from sqlmodel import Field, SQLModel


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    INDEXED = "indexed"
    FAILED = "failed"


class KnowledgeDocument(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    document_id: str = Field(default="", index=True, unique=True)
    filename: str
    text: str = ""
    storage_path: str = ""
    status: DocumentStatus = DocumentStatus.UPLOADED
    chunk_count: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
