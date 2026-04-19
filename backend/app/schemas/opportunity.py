"""
pydantic schemas for the opportunity scout api.

we mirror the orm layer: one schema block for the run (config + coverage),
one for each opportunity (score breakdown + llm reasoning + frozen snapshot)
and one for the scoped chat messages.

the request models ScoutRequest and AskOpportunityRequest carry just what
the user chooses; everything else (weights, coverage, freshness) is derived
server-side and returned in the response so the ui is never left guessing.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.models.opportunity import (
    OpportunityDecision,
    RiskProfile,
    UniverseKind,
)


# ---------------------------------------------------------------------------
# request schemas
# ---------------------------------------------------------------------------


class ScoutRequest(BaseModel):
    """input for POST /opportunities/scout.

    - universe_kind + the matching field (sector / portfolio_id / manual tickers)
      defines what we evaluate.
    - risk_profile picks the weighting regime.
    - the four use_* flags are on by default and let the user mute a signal.
    """

    universe_kind: UniverseKind
    risk_profile: RiskProfile = RiskProfile.MODERATE

    # only meaningful for UniverseKind.SECTOR
    sector: Optional[str] = None

    # only meaningful for UniverseKind.PORTFOLIO
    portfolio_id: Optional[UUID] = None

    # only meaningful for UniverseKind.MANUAL; we normalize to uppercase later
    tickers: Optional[list[str]] = None

    # signal toggles
    use_sentiment: bool = True
    use_prediction: bool = True
    use_fundamentals: bool = True
    use_news: bool = True

    @model_validator(mode="after")
    def _check_universe_fields(self) -> "ScoutRequest":
        """make sure the selected universe has the data it needs.

        we fail fast here instead of silently ignoring the extra fields: if
        the user sends universe_kind=SECTOR with no sector string, that's
        a real configuration error, not a default we should guess.
        """
        if self.universe_kind == UniverseKind.SECTOR and not (self.sector or "").strip():
            raise ValueError("sector is required when universe_kind is SECTOR")
        if self.universe_kind == UniverseKind.PORTFOLIO and self.portfolio_id is None:
            raise ValueError("portfolio_id is required when universe_kind is PORTFOLIO")
        if self.universe_kind == UniverseKind.MANUAL:
            tickers = [t.strip().upper() for t in (self.tickers or []) if t and t.strip()]
            if not tickers:
                raise ValueError("at least one ticker is required for MANUAL universe")
            # small cap so a runaway request cannot walk the whole market
            if len(tickers) > 40:
                raise ValueError("manual universe is capped at 40 tickers")
            self.tickers = tickers
        return self


class AskOpportunityRequest(BaseModel):
    """chat message scoped to a single opportunity."""

    question: str = Field(min_length=2, max_length=600)


# ---------------------------------------------------------------------------
# response schemas
# ---------------------------------------------------------------------------


class ScoreBreakdown(BaseModel):
    """the per-component score we show in the ui.

    each component lives in [-1, 1] except freshness_penalty which is
    non-negative. the final opportunity_score is the weighted sum.
    """

    technical: float
    prediction: float
    sentiment: float
    fundamental: float
    news: float
    risk: float
    freshness_penalty: float
    profile_adjustment: float


class TickerSnapshot(BaseModel):
    """frozen per-ticker data stored on OpportunityItem.snapshot.

    this is what the chat reads to answer questions. we also expose it to
    the frontend so the detail drawer can render charts and tables without
    making extra calls.
    """

    symbol: str
    sector: Optional[str] = None
    as_of: Optional[str] = None  # iso date

    current_price: Optional[float] = None
    return_5d: Optional[float] = None
    return_20d: Optional[float] = None
    return_60d: Optional[float] = None

    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None

    volatility_annualized: Optional[float] = None
    max_drawdown: Optional[float] = None
    sharpe_annualized: Optional[float] = None
    beta: Optional[float] = None

    predicted_return_5d: Optional[float] = None
    prediction_confidence: Optional[float] = None
    prediction_source: Optional[str] = None

    sentiment_score: Optional[float] = None
    sentiment_label: Optional[str] = None
    sentiment_source: Optional[str] = None
    news_count: int = 0
    headlines: list[dict] = Field(default_factory=list)  # {title, url, sentiment_label, published_at}

    pe_ratio: Optional[float] = None
    forward_pe: Optional[float] = None
    eps: Optional[float] = None
    dividend_yield: Optional[float] = None
    market_cap: Optional[float] = None

    data_coverage_days: int = 0
    freshness_days: Optional[int] = None  # days since last observation


class OpportunityReasoning(BaseModel):
    """structured llm output for a single opportunity.

    we keep the fields flat so the drawer can render one section per key.
    prose fields are optional on purpose: when the llm is unavailable we
    leave them empty and the ui switches to a "Deterministic rationale"
    state instead of showing a canned sentence. drivers and risks always
    come from the scorer, so they survive any llm failure.
    """

    headline: Optional[str] = None
    overview: Optional[str] = None
    technical_thesis: Optional[str] = None
    fundamental_thesis: Optional[str] = None
    prediction_signal: Optional[str] = None
    sentiment_context: Optional[str] = None
    risk_caveats: Optional[str] = None
    why_ranked_here: Optional[str] = None
    invalidation: Optional[str] = None

    drivers: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    signals_used: list[str] = Field(default_factory=list)


class OpportunityOut(BaseModel):
    """single item on the shortlist."""

    id: UUID
    run_id: UUID
    rank: int
    symbol: str
    sector: Optional[str] = None

    decision: OpportunityDecision
    confidence: float
    opportunity_score: float
    expected_return_proxy: Optional[float] = None

    scores: ScoreBreakdown
    snapshot: TickerSnapshot
    reasoning: OpportunityReasoning

    created_at: datetime


class ScoutRunSummary(BaseModel):
    """high-level metadata about a scout run."""

    universe_kind: UniverseKind
    universe_label: Optional[str] = None
    risk_profile: RiskProfile

    use_sentiment: bool
    use_prediction: bool
    use_fundamentals: bool
    use_news: bool

    universe_size: int
    evaluated_count: int
    shortlist_count: int
    degraded_count: int
    excluded_count: int

    # iso date string ("YYYY-MM-DD"), not a datetime, so the frontend can
    # show it verbatim. we dropped the datetime to avoid UTC drift — a
    # local-midnight datetime serialized by pydantic turned into the
    # previous calendar day after toISOString on the browser.
    data_as_of: Optional[str] = None
    llm_status: Literal["ok", "unavailable"] = "ok"
    summary_text: Optional[str] = None


class ScoutRunResponse(BaseModel):
    """full response for POST /opportunities/scout and GET /opportunities/scout/{id}."""

    id: UUID
    user_id: UUID
    portfolio_id: Optional[UUID] = None
    created_at: datetime

    summary: ScoutRunSummary
    opportunities: list[OpportunityOut] = Field(default_factory=list)


class OpportunityQuestionOut(BaseModel):
    """one chat turn (question + answer) scoped to an opportunity."""

    id: UUID
    opportunity_id: UUID
    question: str
    answer: str
    llm_status: Literal["ok", "unavailable"] = "ok"
    created_at: datetime
