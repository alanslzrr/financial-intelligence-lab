import uuid
from sqlalchemy import Column, String, DateTime, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database.session import Base


class DocumentExtraction(Base):
    __tablename__ = "document_extractions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
                server_default=text("gen_random_uuid()"))
    event_id = Column(UUID(as_uuid=True),
                      ForeignKey("financial_events.id", ondelete="SET NULL"),
                      nullable=True)
    user_id = Column(UUID(as_uuid=True),
                     ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String(255), nullable=False)
    document_type = Column(String(50), nullable=True)
    file_path = Column(String(500), nullable=False)
    processing_status = Column(String(20), nullable=False, server_default="pending")
    extracted_data = Column(JSONB, nullable=True)
    extraction_metrics = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=text("now()"))
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # relationships
    user = relationship("User", backref="document_extractions")
    event = relationship("FinancialEvent", back_populates="document_extractions")
