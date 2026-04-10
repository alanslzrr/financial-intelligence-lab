"""http client for fetching financial news from finnhub and alpha vantage."""
from datetime import datetime, timedelta

import httpx

from app.core.config.settings import settings


FINNHUB_BASE = "https://finnhub.io/api/v1"
AV_BASE = "https://www.alphavantage.co/query"


class NewsClient:
    def __init__(self):
        # Configuration resolution belongs to the central settings object.
        # BaseSettings already merges real process env vars with config/.env, so
        # clients should not reimplement their own fallback chain with os.getenv.
        self.finnhub_key = settings.FINNHUB_API_KEY
        self.av_key = settings.ALPHA_VANTAGE_API_KEY

    def _finnhub_params(self, symbol: str, days_back: int) -> dict:
        date_from = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
        date_to = datetime.now().strftime("%Y-%m-%d")
        return {
            "symbol": symbol,
            "from": date_from,
            "to": date_to,
            "token": self.finnhub_key,
        }

    async def get_company_news_finnhub(
        self, symbol: str, days_back: int = 7
    ) -> list[dict]:
        """fetches company news from finnhub for the past n days."""
        if not self.finnhub_key:
            raise ValueError("FINNHUB_API_KEY not set")

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{FINNHUB_BASE}/company-news",
                params=self._finnhub_params(symbol, days_back),
                timeout=10.0,
            )
            response.raise_for_status()
            return response.json()

    def get_company_news_finnhub_sync(
        self, symbol: str, days_back: int = 7
    ) -> list[dict]:
        """synchronous variant for use inside non-async code paths."""
        if not self.finnhub_key:
            return []

        try:
            with httpx.Client() as client:
                response = client.get(
                    f"{FINNHUB_BASE}/company-news",
                    params=self._finnhub_params(symbol, days_back),
                    timeout=5.0,
                )
                response.raise_for_status()
                return response.json()
        except Exception:
            return []

    async def get_news_sentiment_av(self, symbol: str, limit: int = 10) -> list[dict]:
        """fetches news with sentiment scores from alpha vantage."""
        if not self.av_key:
            raise ValueError("ALPHA_VANTAGE_API_KEY not set")

        async with httpx.AsyncClient() as client:
            response = await client.get(
                AV_BASE,
                params={
                    "function": "NEWS_SENTIMENT",
                    "tickers": symbol,
                    "limit": limit,
                    "apikey": self.av_key,
                },
                timeout=10.0,
            )
            response.raise_for_status()
            data = response.json()
            return data.get("feed", [])
