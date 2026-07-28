from datetime import datetime
from sqlmodel import Field, SQLModel


class DocumentBase(SQLModel):
    filename: str
    file_type: str
    file_size: int
    status: str = "PROCESSED"  # PROCESSED, PROCESSING, FAILED
    chunk_count: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)


class DocumentRecord(DocumentBase, table=True):
    id: int | None = Field(default=None, primary_key=True)


class DocumentOut(DocumentBase):
    id: int


class DocumentListOut(SQLModel):
    data: list[DocumentOut]
    count: int
