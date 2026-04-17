from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class NewsItem(BaseModel):
    headline: str
    source: str
    url: str
    published_at: datetime
    sentiment_score: float | None = None
    sentiment_label: str | None = None


class SentimentRequest(BaseModel):
    asset_id: UUID
    source: str = "finnhub"
    days_back: int = Field(default=7, ge=1, le=90)


class SentimentResponse(BaseModel):
    symbol: str
    overall_score: float
    overall_label: str
    news_count: int
    items: list[NewsItem]
    data_source: Literal["finnhub_live", "local_json", "parquet_cache", "empty"] = "empty"
    as_of_date: date | None = None


class SentimentScoreOut(BaseModel):
    id: UUID
    asset_id: UUID
    score: float
    label: str
    confidence: float | None
    model_version: str
    source: str | None
    source_text: str | None
    scored_at: datetime

    class Config:
        from_attributes = True
        protected_namespaces = ()


class SentimentTaskResponse(BaseModel):
    task_id: str
    status: str
    message: str
