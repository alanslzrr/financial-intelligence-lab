"""pydantic schemas for the portfolio news radar endpoint."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


SourceStatus = Literal["ok", "degraded", "unavailable"]


class NewsRadarItem(BaseModel):
    headline: str
    source: str
    url: str
    published_at: datetime

    ticker: str | None = Field(
        default=None,
        description="ticker that originated the fetch (direct) or the sector peer that surfaced it",
    )
    sector: str | None = None
    mentioned_symbols: list[str] = Field(default_factory=list)

    sentiment_score: float
    sentiment_label: str
    sentiment_confidence: float

    relevance_score: float = Field(..., ge=0.0, le=1.0)
    exposure_weight: float = Field(
        ...,
        description="portfolio weight associated with this item (0..1)",
    )
    tags: list[str] = Field(default_factory=list)


class PortfolioNewsSummary(BaseModel):
    portfolio_value: Decimal
    total_positions: int = Field(
        ...,
        description="total positions in the portfolio (full portfolio, not capped)",
    )
    tracked_positions: int = Field(
        ...,
        description="positions actually evaluated for news (top-N by weight after cap)",
    )
    positions_with_news: int = Field(
        ...,
        description="tracked positions that have at least one direct news item",
    )
    coverage_pct: float = Field(
        ...,
        description=(
            "fraction of the TRACKED subset covered by at least one DIRECT news item "
            "(normalized: 1.0 = every tracked position has news, independently of the cap). "
            "sector peer items do not contribute to coverage"
        ),
    )
    weighted_sentiment: float
    weighted_sentiment_label: str
    most_impacted_sector: str | None = None
    most_impacted_sector_score: float | None = None


class PortfolioNewsRadarResponse(BaseModel):
    portfolio_id: UUID
    as_of: datetime = Field(
        ...,
        description="server timestamp when the radar was built; always tz-aware UTC",
    )
    summary: PortfolioNewsSummary
    top_alerts: list[NewsRadarItem]
    direct_ticker_news: list[NewsRadarItem]
    sector_news: list[NewsRadarItem]
    source_status: SourceStatus = Field(
        default="ok",
        description=(
            "ok = upstream news source responded for every fetch; "
            "degraded = at least one upstream fetch failed (response is partial); "
            "unavailable = the upstream news source is not configured or rejected every request"
        ),
    )
    degraded: bool = Field(
        default=False,
        description="convenience flag: true when source_status != 'ok'",
    )
    notes: list[str] = Field(default_factory=list)
    prices_stale_days: int | None = Field(
        default=None,
        description=(
            "maximum age in TRADING DAYS (Mon-Fri, excluding weekends) of the "
            "market prices used to compute exposures. null when every tracked "
            "position has prices <= 1 trading day old — e.g. a Friday close "
            "queried on Monday morning is not stale. positions with unknown "
            "age (db fallback without market reference) are excluded from "
            "this value and surfaced in `notes` instead."
        ),
    )
