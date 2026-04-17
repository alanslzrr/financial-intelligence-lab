"""sentiment service backed by cached notebook artifacts with finbert fallback.

runtime policy
--------------
the service is nominally "live-first": on each request it tries Finnhub's
public news endpoint and scores the headlines with FinBERT. Finnhub's free
tier allows aprox 60 req/min, so under any sustained usage the request either
hits the rate limit or returns empty/stale headlines. in both cases the
service falls back to ``resources/datasets/sentiment/headline_scores.parquet``
(a notebook-exported cache covering 2020-2023). (obviously some redundant but 
better than have a error or empty response)

"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal

import pandas as pd
from sqlalchemy.orm import Session

from app.clients.news_client import NewsClient
from app.core.paths import DATASETS_ROOT
from app.ml.finbert_scorer import finbert_scorer
from app.models.asset import AssetType
from app.models.sentiment_score import SentimentScore
from app.repositories.asset import AssetRepository
from app.repositories.portfolio import PortfolioRepository
from app.schemas.sentiment import NewsItem, SentimentResponse
from app.utils.news_normalizer import normalize as normalize_news_item


class SentimentService:
    def __init__(self, db: Session | None = None):
        self.db = db
        self.news_client = NewsClient()
        self.asset_repo = AssetRepository(db) if db is not None else None
        self.portfolio_repo = PortfolioRepository(db) if db is not None else None
        self._headline_scores: pd.DataFrame | None = None
        self.news_root = DATASETS_ROOT / "news"
        self.headline_scores_path = DATASETS_ROOT / "sentiment" / "headline_scores.parquet"

    def _load_headline_scores(self) -> None:
        if self._headline_scores is None and self.headline_scores_path.exists():
            frame = pd.read_parquet(self.headline_scores_path)
            frame["ticker"] = frame["ticker"].astype(str).str.upper()
            frame["date"] = pd.to_datetime(frame["date"], utc=False)
            self._headline_scores = frame

    def _label_for_score(self, score: float) -> str:
        if score > 0.05:
            return "positive"
        if score < -0.05:
            return "negative"
        return "neutral"

    def _cached_items(self, symbol: str, limit: int = 10) -> list[NewsItem]:
        self._load_headline_scores()
        if self._headline_scores is None:
            return []

        rows = self._headline_scores[self._headline_scores["ticker"] == symbol.upper()]
        if rows.empty:
            return []

        latest = rows.sort_values(["date", "confidence"], ascending=[False, False]).head(limit)
        items = []
        for row in latest.itertuples(index=False):
            items.append(
                NewsItem(
                    headline=row.headline,
                    source="cached_dataset",
                    url="",
                    published_at=pd.Timestamp(row.date).to_pydatetime(),
                    sentiment_score=float(row.score),
                    sentiment_label=row.label,
                )
            )
        return items

    def _score_raw_items(self, raw_items: list[dict], limit: int = 10) -> list[NewsItem]:
        """normalize and score raw news items with FinBERT."""
        scored: list[NewsItem] = []
        for item in raw_items[:limit]:
            parsed = self._normalize_news_item(item)
            if not parsed:
                continue
            score, label, _confidence = finbert_scorer.score(parsed["headline"])
            scored.append(
                NewsItem(
                    headline=parsed["headline"],
                    source=parsed["source"],
                    url=parsed["url"],
                    published_at=parsed["published_at"],
                    sentiment_score=score,
                    sentiment_label=label,
                )
            )
        return scored

    def _parse_raw_news_file(self, path: Path) -> list[dict]:
        if not path.exists():
            return []

        payload = json.loads(path.read_text())
        if isinstance(payload, dict):
            if "feed" in payload and isinstance(payload["feed"], list):
                return payload["feed"]
            if "data" in payload and isinstance(payload["data"], list):
                return payload["data"]
            if "items" in payload and isinstance(payload["items"], list):
                return payload["items"]
            if "news" in payload and isinstance(payload["news"], list):
                return payload["news"]
            return []

        if isinstance(payload, list):
            return payload

        return []

    def _normalize_news_item(self, item: dict) -> dict | None:
        normalized = normalize_news_item(item, fetched_for="", fetched_via="direct")
        return normalized.to_basic_dict() if normalized is not None else None

    def _as_of_date(self, items: list[NewsItem]) -> date | None:
        if not items:
            return None
        return max(item.published_at for item in items).date()

    def _build_response(
        self,
        symbol: str,
        items: list[NewsItem],
        data_source: Literal["finnhub_live", "local_json", "parquet_cache", "empty"],
    ) -> SentimentResponse:
        if not items:
            return SentimentResponse(
                symbol=symbol.upper(),
                overall_score=0.0,
                overall_label="neutral",
                news_count=0,
                items=[],
                data_source="empty",
                as_of_date=None,
            )
        overall_score = float(sum(item.sentiment_score or 0.0 for item in items) / max(len(items), 1))
        return SentimentResponse(
            symbol=symbol.upper(),
            overall_score=round(overall_score, 4),
            overall_label=self._label_for_score(overall_score),
            news_count=len(items),
            items=items,
            data_source=data_source,
            as_of_date=self._as_of_date(items),
        )

    def get_symbol_sentiment_sync(self, symbol: str, limit: int = 10) -> SentimentResponse:
        # live-first: try Finnhub synchronously, fall back to cache
        live_items = self.news_client.get_company_news_finnhub_sync(symbol.upper(), days_back=7)
        if live_items:
            scored = self._score_raw_items(live_items, limit=limit)
            if scored:
                return self._build_response(symbol, scored, "finnhub_live")

        cached = self._cached_items(symbol, limit=limit)
        return self._build_response(symbol, cached, "parquet_cache")

    async def get_symbol_sentiment(self, symbol: str, limit: int = 10) -> SentimentResponse:
        # live-first: try Finnhub async, then JSON files, then parquet cache
        try:
            live_items = await self.news_client.get_company_news_finnhub(symbol.upper(), days_back=7)
        except Exception:
            live_items = []

        if live_items:
            scored = self._score_raw_items(live_items, limit=limit)
            if scored:
                return self._build_response(symbol, scored, "finnhub_live")

        # fallback: local JSON files
        candidate_files = [
            self.news_root / f"{symbol.upper()}_combined.json",
            self.news_root / f"{symbol.upper()}_news.json",
            self.news_root / f"{symbol.upper()}_finnhub.json",
            self.news_root / f"{symbol.upper()}_fnspid.json",
        ]
        for path in candidate_files:
            raw_items = self._parse_raw_news_file(path)
            if raw_items:
                scored = self._score_raw_items(raw_items, limit=limit)
                if scored:
                    return self._build_response(symbol, scored, "local_json")

        # last resort: parquet cache
        cached = self._cached_items(symbol, limit=limit)
        return self._build_response(symbol, cached, "parquet_cache")

    async def get_portfolio_sentiment(self, portfolio_id) -> dict:
        if self.portfolio_repo is None:
            raise ValueError("database session is required for portfolio sentiment")

        portfolio = self.portfolio_repo.get_with_positions(portfolio_id)
        if portfolio is None:
            raise ValueError(f"portfolio {portfolio_id} not found")

        assets: dict[str, dict] = {}
        scores: list[float] = []
        for position in portfolio.assets:
            sentiment = await self.get_symbol_sentiment(position.asset_symbol, limit=10)
            assets[position.asset_symbol.upper()] = sentiment.model_dump(mode="json")
            scores.append(sentiment.overall_score)

        overall_score = float(sum(scores) / max(len(scores), 1)) if scores else 0.0
        return {
            "portfolio_id": str(portfolio_id),
            "overall_score": round(overall_score, 4),
            "overall_label": self._label_for_score(overall_score),
            "assets": assets,
        }

    def save_symbol_sentiment(self, symbol: str, response: SentimentResponse) -> SentimentScore | None:
        if self.db is None or self.asset_repo is None:
            return None

        asset = self.asset_repo.get_by_symbol(symbol.upper())
        if asset is None:
            asset = self.asset_repo.get_or_create(
                symbol=symbol.upper(),
                name=symbol.upper(),
                asset_type=AssetType.STOCK,
                currency="USD",
            )

        sentiment = SentimentScore(
            asset_id=asset.id,
            score=response.overall_score,
            label=response.overall_label,
            confidence=None,
            model_version="finbert-v1",
            source=response.data_source if response.news_count else "none",
            source_text=response.items[0].headline if response.items else None,
        )
        self.db.add(sentiment)
        self.db.commit()
        self.db.refresh(sentiment)
        return sentiment
