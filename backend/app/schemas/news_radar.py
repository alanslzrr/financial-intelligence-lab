"""pydantic schemas for the portfolio news radar endpoint."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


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
    total_positions: int
    positions_with_news: int
    coverage_pct: float = Field(
        ...,
        description="fraction of portfolio weight covered by at least one news item",
    )
    weighted_sentiment: float
    weighted_sentiment_label: str
    most_impacted_sector: str | None = None
    most_impacted_sector_score: float | None = None


class PortfolioNewsRadarResponse(BaseModel):
    portfolio_id: UUID
    as_of: datetime
    summary: PortfolioNewsSummary
    top_alerts: list[NewsRadarItem]
    direct_ticker_news: list[NewsRadarItem]
    sector_news: list[NewsRadarItem]
    degraded: bool = Field(
        default=False,
        description="true when one or more upstream fetches failed and the radar was built with partial data",
    )
    notes: list[str] = Field(default_factory=list)
