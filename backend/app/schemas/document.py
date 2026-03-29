from pydantic import BaseModel
from datetime import date, datetime
from uuid import UUID


class ExtractedOperation(BaseModel):
    date: date | None = None
    description: str | None = None
    amount: float | None = None
    currency: str | None = None
    operation_type: str | None = None
    raw_text: str


class DocumentUpload(BaseModel):
    filename: str
    content_type: str


class ExtractionResponse(BaseModel):
    filename: str
    raw_text: str
    operations: list[ExtractedOperation]
    total_extracted: int
    confidence: float | None = None


class DocumentExtractionOut(BaseModel):
    id: UUID
    filename: str
    document_type: str | None
    processing_status: str
    extracted_data: dict | None
    extraction_metrics: dict | None
    created_at: datetime
    completed_at: datetime | None

    class Config:
        from_attributes = True


class DocumentTaskResponse(BaseModel):
    task_id: str
    status: str
    message: str
