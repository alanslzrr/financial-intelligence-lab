"""
client for twelve data api.

we use this as a fallback when alpha vantage hits its rate limit.
twelve data has the same data (ohlcv, quotes, search) but with
800 credits/day on the free tier instead of 25.

we normalize all responses to the same format as alpha vantage
so the market service does not need to know which provider answered.

docs: https://twelvedata.com/docs
"""
import logging
from typing import Optional, Dict, List, Any
from datetime import datetime

import httpx
from app.core.config import settings


logger = logging.getLogger(__name__)


class TwelveDataClient:
    """
    client for twelve data api.

    twelve data is our market-data fallback when the primary provider is
    unavailable or rate-limited.

    we implement the same three methods as alpha vantage:
    - get_quote: current price
    - get_daily_prices: ohlcv historical
    - search_symbol: symbol search
    """

    BASE_URL = "https://api.twelvedata.com"
    TIMEOUT = 10.0

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.TWELVE_DATA_API_KEY
        self.client = httpx.Client(timeout=self.TIMEOUT)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.client.close()

    def _request(self, endpoint: str, params: Dict[str, str]) -> Dict[str, Any]:
        if not self.api_key:
            raise ValueError("TWELVE_DATA_API_KEY not configured in config/")

        params["apikey"] = self.api_key
        url = f"{self.BASE_URL}/{endpoint}"

        logger.info(f"twelve data request: {endpoint} - {params.get('symbol', 'N/A')}")

        response = self.client.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        # twelve data returns errors with a "code" field
        if isinstance(data, dict) and data.get("code") in (400, 401, 403, 404, 429):
            msg = data.get("message", "unknown error")
            raise Exception(f"twelve data error ({data['code']}): {msg}")

        return data

    def get_quote(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        gets current quote. returns the same format as alpha vantage client:
        {"symbol", "price", "open", "high", "low", "volume", "change", "change_percent", "timestamp"}
        """
        try:
            data = self._request("quote", {"symbol": symbol.upper()})

            if not data or "close" not in data:
                logger.warning(f"twelve data: no quote for {symbol}")
                return None

            price = float(data.get("close", 0))
            open_price = float(data.get("open", 0))
            change = float(data.get("change", 0))
            pct = data.get("percent_change", "0")

            return {
                "symbol": data.get("symbol", symbol.upper()),
                "price": price,
                "open": open_price,
                "high": float(data.get("high", 0)),
                "low": float(data.get("low", 0)),
                "volume": int(data.get("volume", 0)),
                "change": change,
                "change_percent": f"{pct}%",
                "timestamp": data.get("datetime", datetime.now().strftime("%Y-%m-%d")),
            }

        except Exception as e:
            logger.error(f"twelve data: error getting quote for {symbol}: {e}")
            return None

    def get_daily_prices(
        self,
        symbol: str,
        outputsize: str = "compact"
    ) -> Optional[List[Dict[str, Any]]]:
        """
        gets daily ohlcv. returns the same format as alpha vantage client:
        [{"date", "open", "high", "low", "close", "volume"}, ...]
        sorted by date descending.
        """
        try:
            size = "100" if outputsize == "compact" else "500"

            data = self._request("time_series", {
                "symbol": symbol.upper(),
                "interval": "1day",
                "outputsize": size,
            })

            values = data.get("values", [])
            if not values:
                logger.warning(f"twelve data: no historical data for {symbol}")
                return None

            prices = []
            for row in values:
                prices.append({
                    "date": row["datetime"].split(" ")[0],  # "2024-12-05 00:00:00" -> "2024-12-05"
                    "open": float(row.get("open", 0)),
                    "high": float(row.get("high", 0)),
                    "low": float(row.get("low", 0)),
                    "close": float(row.get("close", 0)),
                    "volume": int(row.get("volume", 0)),
                })

            # twelve data returns most recent first, same as our contract
            prices.sort(key=lambda x: x["date"], reverse=True)
            return prices

        except Exception as e:
            logger.error(f"twelve data: error getting daily prices for {symbol}: {e}")
            return None

    def search_symbol(self, keywords: str) -> Optional[List[Dict[str, Any]]]:
        """
        searches symbols. returns the same format as alpha vantage client:
        [{"symbol", "name", "type", "region", "currency"}, ...]
        """
        try:
            data = self._request("symbol_search", {"symbol": keywords})

            results = data.get("data", [])
            if not results:
                logger.info(f"twelve data: no results for '{keywords}'")
                return []

            matches = []
            for item in results:
                matches.append({
                    "symbol": item.get("symbol", ""),
                    "name": item.get("instrument_name", ""),
                    "type": item.get("instrument_type", ""),
                    "region": item.get("country", ""),
                    "currency": item.get("currency", "USD"),
                })

            return matches

        except Exception as e:
            logger.error(f"twelve data: error searching '{keywords}': {e}")
            return []

    def close(self):
        self.client.close()
