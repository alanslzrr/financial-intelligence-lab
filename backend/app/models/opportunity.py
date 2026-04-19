"""
Orm models for the opportunity scout.

This scout is a screener that evaluates a ticker universe, applies a risk
profile, ranks the universe deterministically, and then asks an llm to
reason only about the shortlist. everything we persist here is snapshot
data so the ranking and the chat that follows it can agree on the same
numbers.

we keep three tables:
    - opportunity_scout_runs: one row per scout execution (universe, profile,
      signal toggles, freshness metadata).
    - opportunity_items: one row per candidate that ended up on the shortlist,
      with its score breakdown, decision and llm reasoning.
    - opportunity_questions: chat history scoped to a single opportunity.
      the llm answers off the frozen snapshot, not live data.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Enum as SQLEnum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class RiskProfile(str, enum.Enum):
    """risk profile chosen by the user.

    each value selects a different set of weights on the score components.
    we treat conservative, moderate and aggressive as three preset regimes;
    horizon and max drawdown are internal assumptions, not user inputs.
    """
    CONSERVATIVE = "CONSERVATIVE"
    MODERATE = "MODERATE"
    AGGRESSIVE = "AGGRESSIVE"


class UniverseKind(str, enum.Enum):
    """where the ticker list comes from.

    SP52: the 52-ticker research universe (experiment_metadata.json).
    SECTOR: every ticker in a given sector of that universe.
    PORTFOLIO: positions of the selected portfolio.
    MANUAL: tickers provided by the user.
    """
    SP52 = "SP52"
    SECTOR = "SECTOR"
    PORTFOLIO = "PORTFOLIO"
    MANUAL = "MANUAL"


class OpportunityDecision(str, enum.Enum):
    """final label attached to each opportunity by the scoring engine.

    we keep it as an enum so the frontend can render badges consistently.
    BUY_CANDIDATE goes to the top of the list; INSUFFICIENT_CONVICTION
    means we looked but nothing there cleared the bar.
    """
    BUY_CANDIDATE = "BUY_CANDIDATE"
    WATCH = "WATCH"
    AVOID = "AVOID"
    INSUFFICIENT_CONVICTION = "INSUFFICIENT_CONVICTION"


class OpportunityScoutRun(Base):
    """one scout execution.

    we store the full configuration (universe kind, risk profile, signal
    toggles) plus coverage metrics so the user can see, after the fact,
    how much of the requested universe actually had usable data.

    the llm_status field lets the ui show a small banner when the openai
    call fell back to the deterministic ranking.
    """
    __tablename__ = "opportunity_scout_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # portfolio is only meaningful for UniverseKind.PORTFOLIO; other kinds
    # leave it null. we keep it nullable rather than forcing a dummy row.
    portfolio_id = Column(
        UUID(as_uuid=True),
        ForeignKey("portfolios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    universe_kind = Column(SQLEnum(UniverseKind), nullable=False)
    universe_label = Column(String(200), nullable=True)  # eg "Sector: Technology" or "Manual: 7 tickers"
    risk_profile = Column(SQLEnum(RiskProfile), nullable=False, index=True)

    # signal toggles exactly as they came in. the frontend shows which ones
    # were active next to every opportunity so the output is transparent.
    use_sentiment = Column(Integer, default=1, nullable=False)
    use_prediction = Column(Integer, default=1, nullable=False)
    use_fundamentals = Column(Integer, default=1, nullable=False)
    use_news = Column(Integer, default=1, nullable=False)

    # coverage metrics captured at run time.
    universe_size = Column(Integer, default=0, nullable=False)
    evaluated_count = Column(Integer, default=0, nullable=False)
    shortlist_count = Column(Integer, default=0, nullable=False)
    degraded_count = Column(Integer, default=0, nullable=False)  # tickers with partial data
    excluded_count = Column(Integer, default=0, nullable=False)  # tickers dropped entirely

    data_as_of = Column(DateTime, nullable=True)  # oldest snapshot date across tickers
    llm_status = Column(String(20), default="ok", nullable=False)  # "ok" or "unavailable"

    # we freeze the requested universe and the full ranking so the chat
    # can answer questions like "why is X ranked lower than Y".
    universe_snapshot = Column(JSON, default=list, nullable=False)
    ranking_snapshot = Column(JSON, default=list, nullable=False)
    summary_text = Column(Text, nullable=True)  # one-paragraph llm summary of the run

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User")
    portfolio = relationship("Portfolio")
    opportunities = relationship(
        "OpportunityItem",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="OpportunityItem.rank",
    )

    def __repr__(self) -> str:
        return (
            f"<OpportunityScoutRun(id={self.id}, universe={self.universe_kind}, "
            f"profile={self.risk_profile}, shortlist={self.shortlist_count})>"
        )


class OpportunityItem(Base):
    """one opportunity on the shortlist.

    we store the deterministic score breakdown (one column per component),
    the final decision, and the llm reasoning as structured json. the
    feature snapshot itself (the per-ticker data used by the scorer) is
    stored as json in `snapshot` so the chat can answer without recomputing.
    """
    __tablename__ = "opportunity_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id = Column(
        UUID(as_uuid=True),
        ForeignKey("opportunity_scout_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    rank = Column(Integer, nullable=False)
    symbol = Column(String(20), nullable=False, index=True)
    sector = Column(String(80), nullable=True)

    decision = Column(SQLEnum(OpportunityDecision), nullable=False)
    confidence = Column(Float, default=0.0, nullable=False)  # 0..1

    # score breakdown. we keep every component explicit so the ui can
    # render a bar chart without guessing what goes where.
    opportunity_score = Column(Float, default=0.0, nullable=False)
    technical_score = Column(Float, default=0.0, nullable=False)
    prediction_score = Column(Float, default=0.0, nullable=False)
    sentiment_score = Column(Float, default=0.0, nullable=False)
    fundamental_score = Column(Float, default=0.0, nullable=False)
    news_score = Column(Float, default=0.0, nullable=False)
    risk_score = Column(Float, default=0.0, nullable=False)
    freshness_penalty = Column(Float, default=0.0, nullable=False)
    profile_adjustment = Column(Float, default=0.0, nullable=False)

    expected_return_proxy = Column(Float, nullable=True)  # 5d predicted return if we had it

    # frozen per-ticker snapshot (price, returns, indicators, sentiment, news,
    # fundamentals, freshness). the chat tool reads from here.
    snapshot = Column(JSON, default=dict, nullable=False)

    # llm output: drivers, risks, reasoning, invalidators, etc.
    llm_reasoning = Column(JSON, default=dict, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    run = relationship("OpportunityScoutRun", back_populates="opportunities")
    questions = relationship(
        "OpportunityQuestion",
        back_populates="opportunity",
        cascade="all, delete-orphan",
        order_by="OpportunityQuestion.created_at",
    )

    def __repr__(self) -> str:
        return (
            f"<OpportunityItem(symbol={self.symbol}, rank={self.rank}, "
            f"decision={self.decision}, score={self.opportunity_score:.2f})>"
        )


class OpportunityQuestion(Base):
    """scoped chat message for a single opportunity.

    the answer is generated against the frozen snapshot stored on the
    parent OpportunityItem; we never hit live data from the chat. we
    only persist a row when the llm actually produced a reply — if the
    call fails we raise up to the router (503) so the user can retry
    instead of seeing a fake message.
    """
    __tablename__ = "opportunity_questions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id = Column(
        UUID(as_uuid=True),
        ForeignKey("opportunity_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    llm_status = Column(String(20), default="ok", nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    opportunity = relationship("OpportunityItem", back_populates="questions")
    user = relationship("User")

    def __repr__(self) -> str:
        return f"<OpportunityQuestion(opportunity_id={self.opportunity_id})>"
