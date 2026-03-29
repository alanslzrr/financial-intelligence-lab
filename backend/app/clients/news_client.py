"""http client for fetching financial news from finnhub and alpha vantage."""
import os
import httpx
from datetime import datetime, timedelta


FINNHUB_BASE = "https://finnhub.io/api/v1"
AV_BASE = "https://www.alphavantage.co/query"


class NewsClient:
    def __init__(self):
        self.finnhub_key = os.getenv("FINNHUB_API_KEY")
        self.av_key = os.getenv("ALPHA_VANTAGE_API_KEY")

    async def get_company_news_finnhub(
        self, symbol: str, days_back: int = 7
    ) -> list[dict]:
        """fetches company news from finnhub for the past n days."""
        if not self.finnhub_key:
            raise ValueError("FINNHUB_API_KEY not set")

        date_from = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
        date_to = datetime.now().strftime("%Y-%m-%d")

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{FINNHUB_BASE}/company-news",
                params={
                    "symbol": symbol,
                    "from": date_from,
                    "to": date_to,
                    "token": self.finnhub_key,
                },
                timeout=10.0,
            )
            response.raise_for_status()
            return response.json()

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
