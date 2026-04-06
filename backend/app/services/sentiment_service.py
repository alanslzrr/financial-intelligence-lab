"""sentiment service backed by cached notebook artifacts with finbert fallback."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from app.clients.news_client import NewsClient
from app.core.paths import DATASETS_ROOT
from app.models.asset import AssetType
from app.models.sentiment_score import SentimentScore
from app.repositories.asset import AssetRepository
from app.repositories.portfolio import PortfolioRepository
from app.schemas.sentiment import NewsItem, SentimentResponse


class SentimentService:
    def __init__(self, db: Session | None = None):
        self.db = db
        self.news_client = NewsClient()
        self.asset_repo = AssetRepository(db) if db is not None else None
        self.portfolio_repo = PortfolioRepository(db) if db is not None else None
        self._tokenizer = None
        self._model = None
        self._headline_scores: pd.DataFrame | None = None
        self.news_root = DATASETS_ROOT / "news"
        self.headline_scores_path = DATASETS_ROOT / "sentiment" / "headline_scores.parquet"

    def _load_model(self):
        if self._model is None:
            import torch
            from transformers import BertForSequenceClassification, BertTokenizer

            self._tokenizer = BertTokenizer.from_pretrained("ProsusAI/finbert")
            self._model = BertForSequenceClassification.from_pretrained("ProsusAI/finbert")
            self._model.eval()

    def _score_text(self, text: str) -> tuple[float, str, float]:
        import torch

        self._load_model()
        inputs = self._tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
        with torch.no_grad():
            logits = self._model(**inputs).logits
        probs = torch.softmax(logits, dim=-1).squeeze()
        label_map = {0: "positive", 1: "negative", 2: "neutral"}
        label_idx = int(probs.argmax().item())
        score = float((probs[0] - probs[1]).item())
        confidence = float(probs[label_idx].item())
        return round(score, 4), label_map[label_idx], round(confidence, 4)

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
        headline = item.get("headline") or item.get("title")
        if not headline:
            return None

        published_at = item.get("datetime") or item.get("published_at") or item.get("date")
        if isinstance(published_at, (int, float)):
            published_at = datetime.utcfromtimestamp(published_at)
        else:
            published_at = pd.to_datetime(published_at, utc=False, errors="coerce")
            published_at = None if pd.isna(published_at) else published_at.to_pydatetime()

        if published_at is None:
            published_at = datetime.utcnow()

        return {
            "headline": str(headline),
            "source": str(item.get("source") or item.get("site") or "external_news"),
            "url": str(item.get("url") or item.get("link") or ""),
            "published_at": published_at,
        }

    def get_symbol_sentiment_sync(self, symbol: str, limit: int = 10) -> SentimentResponse:
        items = self._cached_items(symbol, limit=limit)
        if not items:
            return SentimentResponse(
                symbol=symbol.upper(),
                overall_score=0.0,
                overall_label="neutral",
                news_count=0,
                items=[],
            )

        overall_score = float(sum(item.sentiment_score or 0.0 for item in items) / max(len(items), 1))
        return SentimentResponse(
            symbol=symbol.upper(),
            overall_score=round(overall_score, 4),
            overall_label=self._label_for_score(overall_score),
            news_count=len(items),
            items=items,
        )

    async def get_symbol_sentiment(self, symbol: str, limit: int = 10) -> SentimentResponse:
        cached = self.get_symbol_sentiment_sync(symbol, limit=limit)
        if cached.news_count > 0:
            return cached

        candidate_files = [
            self.news_root / f"{symbol.upper()}_combined.json",
            self.news_root / f"{symbol.upper()}_news.json",
            self.news_root / f"{symbol.upper()}_finnhub.json",
            self.news_root / f"{symbol.upper()}_fnspid.json",
        ]

        raw_items = []
        for path in candidate_files:
            raw_items = self._parse_raw_news_file(path)
            if raw_items:
                break

        if not raw_items:
            try:
                raw_items = await self.news_client.get_company_news_finnhub(symbol.upper(), days_back=7)
            except Exception:
                raw_items = []

        normalized = []
        for item in raw_items[:limit]:
            parsed = self._normalize_news_item(item)
            if parsed:
                normalized.append(parsed)

        scored_items: list[NewsItem] = []
        for item in normalized:
            score, label, _confidence = self._score_text(item["headline"])
            scored_items.append(
                NewsItem(
                    headline=item["headline"],
                    source=item["source"],
                    url=item["url"],
                    published_at=item["published_at"],
                    sentiment_score=score,
                    sentiment_label=label,
                )
            )

        overall_score = float(sum(item.sentiment_score or 0.0 for item in scored_items) / max(len(scored_items), 1))
        return SentimentResponse(
            symbol=symbol.upper(),
            overall_score=round(overall_score, 4),
            overall_label=self._label_for_score(overall_score),
            news_count=len(scored_items),
            items=scored_items,
        )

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
            source="cached_dataset" if response.news_count else "none",
            source_text=response.items[0].headline if response.items else None,
        )
        self.db.add(sentiment)
        self.db.commit()
        self.db.refresh(sentiment)
        return sentiment
