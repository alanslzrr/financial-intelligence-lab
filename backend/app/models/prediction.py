import uuid
from sqlalchemy import Column, String, Integer, Numeric, DateTime, ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database.session import Base


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
                server_default=text("gen_random_uuid()"))
    asset_id = Column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="CASCADE"),
                      nullable=False)
    event_id = Column(UUID(as_uuid=True),
                      ForeignKey("financial_events.id", ondelete="SET NULL"),
                      nullable=True)
    model_name = Column(String(50), nullable=False)
    horizon_days = Column(Integer, nullable=False)
    predicted_price = Column(Numeric(12, 4), nullable=False)
    predicted_direction = Column(String(10), nullable=True)
    confidence = Column(Numeric(5, 4), nullable=True)
    features_used = Column(JSONB, nullable=True)
    predicted_at = Column(DateTime(timezone=True), server_default=text("now()"))

    # relationships
    asset = relationship("Asset", backref="predictions")
    event = relationship("FinancialEvent", back_populates="predictions")
