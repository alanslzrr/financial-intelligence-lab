import uuid
from sqlalchemy import Column, String, Numeric, DateTime, Text, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database.session import Base


class SentimentScore(Base):
    __tablename__ = "sentiment_scores"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
                server_default=text("gen_random_uuid()"))
    asset_id = Column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="CASCADE"),
                      nullable=False)
    event_id = Column(UUID(as_uuid=True),
                      ForeignKey("financial_events.id", ondelete="SET NULL"),
                      nullable=True)
    score = Column(Numeric(6, 4), nullable=False)
    label = Column(String(20), nullable=False)
    confidence = Column(Numeric(5, 4), nullable=True)
    model_version = Column(String(50), nullable=False)
    source = Column(String(100), nullable=True)
    source_text = Column(Text, nullable=True)
    scored_at = Column(DateTime(timezone=True), server_default=text("now()"))

    # relationships
    asset = relationship("Asset", backref="sentiment_scores")
    event = relationship("FinancialEvent", back_populates="sentiment_scores")
