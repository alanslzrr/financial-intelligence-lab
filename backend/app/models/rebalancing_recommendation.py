import uuid
from sqlalchemy import (Column, String, Integer, Boolean, Numeric,
                        DateTime, ForeignKey, text)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import backref, relationship
from app.core.database.session import Base


class RebalancingRecommendation(Base):
    __tablename__ = "rebalancing_recommendations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
                server_default=text("gen_random_uuid()"))
    portfolio_id = Column(UUID(as_uuid=True),
                          ForeignKey("portfolios.id", ondelete="CASCADE"),
                          nullable=False)
    current_weights = Column(JSONB, nullable=False)
    recommended_weights = Column(JSONB, nullable=False)
    trades = Column(JSONB, nullable=False)
    signals_used = Column(JSONB, nullable=True)
    constraints_config = Column(JSONB, nullable=False)
    all_constraints_satisfied = Column(Boolean, nullable=False, server_default="true")
    solver_time_ms = Column(Integer, nullable=True)
    sharpe_before = Column(Numeric(8, 4), nullable=True)
    sharpe_after = Column(Numeric(8, 4), nullable=True)
    status = Column(String(20), nullable=False, server_default="pending")
    created_at = Column(DateTime(timezone=True), server_default=text("now()"))

    # relationships
    # without the cascade, deleting a portfolio sets portfolio_id to null and
    # violates the not-null constraint instead of removing the recommendations
    portfolio = relationship(
        "Portfolio",
        backref=backref(
            "rebalancing_recommendations",
            cascade="all, delete-orphan",
            passive_deletes=True,
        ),
    )
