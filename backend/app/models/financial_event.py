import uuid
from sqlalchemy import Column, String, DateTime, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database.session import Base


class FinancialEvent(Base):
    __tablename__ = "financial_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
                server_default=text("gen_random_uuid()"))
    event_type = Column(String(50), nullable=False, index=True)
    entity_type = Column(String(30), nullable=False)
    entity_id = Column(UUID(as_uuid=True), nullable=False)
    title = Column(String(500), nullable=True)
    payload = Column(JSONB, nullable=False, server_default="{}")
    created_at = Column(DateTime(timezone=True), server_default=text("now()"))

    # relationships
    sentiment_scores = relationship("SentimentScore", back_populates="event")
    predictions = relationship("Prediction", back_populates="event")
    rebalancing_recommendations = relationship(
        "RebalancingRecommendation", back_populates="event"
    )
    document_extractions = relationship("DocumentExtraction", back_populates="event")
