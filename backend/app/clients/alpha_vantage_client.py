"""
client for alpha vantage api.

we use this to fetch financial market data:
- current prices (quote endpoint)
- historical data (time series daily)
- symbol search

official docs: https://www.alphavantage.co/documentation/
"""
import logging
from typing import Optional, Dict, List, Any
from datetime import datetime, timedelta
from decimal import Decimal

import httpx
from app.core.config import settings


logger = logging.getLogger(__name__)


class AlphaVantageClient:
    """
    client to interact with the alpha vantage api.

    alpha vantage gives us free market data with rate limiting:
    - free tier: 25 requests/day, 5 requests/minute
    - we should cache results so we dont hit the limits

    main endpoints we use:
    - GLOBAL_QUOTE: current price of an asset
    - TIME_SERIES_DAILY: daily historical data
    - SYMBOL_SEARCH: search symbols by keywords
    """

    BASE_URL = "https://www.alphavantage.co/query"
    TIMEOUT = 10.0  # seconds

    def __init__(self, api_key: Optional[str] = None):
        """
        sets up the client.

        args:
            api_key: alpha vantage api key (falls back to settings if not given)
        """
        self.api_key = api_key or settings.alpha_vantage_api_key
        self.client = httpx.Client(timeout=self.TIMEOUT)

    def __enter__(self):
        """context manager support."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """closes the client when leaving the context."""
        self.client.close()

    def _make_request(self, params: Dict[str, str]) -> Dict[str, Any]:
        """
        sends a request to the api.

        args:
            params: query parameters

        returns:
            parsed json response

        raises:
            ValueError: if no api key is configured
            httpx.HTTPError: if the request fails
            Exception: if the api returns an error
        """
        if not self.api_key:
            raise ValueError(
                "alpha vantage api key no configurada. "
                "configura ALPHA_VANTAGE_API_KEY en .env"
            )

        # add api key to the params
        params["apikey"] = self.api_key

        logger.info(f"alpha vantage request: {params.get('function')} - {params.get('symbol', 'N/A')}")

        try:
            response = self.client.get(self.BASE_URL, params=params)
            response.raise_for_status()
            data = response.json()

            # alpha vantage returns errors inside the json body
            if "Error Message" in data:
                raise Exception(f"alpha vantage error: {data['Error Message']}")

            if "Note" in data:
                raise Exception(
                    f"alpha vantage rate limit: {data['Note']}. "
                    "free tier allows 25 requests/day, 5/minute"
                )

            if "Information" in data:
                raise Exception(
                    f"alpha vantage rate limit: {data['Information']}"
                )

            return data

        except httpx.HTTPError as e:
            logger.error(f"error en peticion alpha vantage: {e}")
            raise

    def get_quote(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        gets the current quote for an asset.

        we call the GLOBAL_QUOTE endpoint which returns:
        - current price
        - open price
        - high and low of the day
        - volume
        - change and percent change

        args:
            symbol: asset ticker (e.g. "AAPL", "MSFT")

        returns:
            dict with quote data or none if not found
            format:
            {
                "symbol": "AAPL",
                "price": 150.25,
                "open": 149.80,
                "high": 151.00,
                "low": 149.50,
                "volume": 50000000,
                "change": 0.45,
                "change_percent": "0.30%",
                "timestamp": "2024-12-05"
            }
        """
        params = {
            "function": "GLOBAL_QUOTE",
            "symbol": symbol.upper()
        }

        # we let _make_request raise on rate limits so the provider
        # circuit breaker can detect them and skip us next time
        data = self._make_request(params)

        if "Global Quote" not in data or not data["Global Quote"]:
            logger.warning(f"no quote data for {symbol}")
            return None

        quote = data["Global Quote"]

        return {
            "symbol": quote.get("01. symbol", symbol.upper()),
            "price": float(quote.get("05. price", 0)),
            "open": float(quote.get("02. open", 0)),
            "high": float(quote.get("03. high", 0)),
            "low": float(quote.get("04. low", 0)),
            "volume": int(quote.get("06. volume", 0)),
            "change": float(quote.get("09. change", 0)),
            "change_percent": quote.get("10. change percent", "0%"),
            "timestamp": quote.get("07. latest trading day", datetime.now().strftime("%Y-%m-%d"))
        }

    def get_daily_prices(
        self,
        symbol: str,
        outputsize: str = "compact"
    ) -> Optional[List[Dict[str, Any]]]:
        """
        gets daily historical data for an asset.

        we call the TIME_SERIES_DAILY endpoint which gives us OHLCV
        (open, high, low, close, volume) for each day.

        args:
            symbol: asset ticker
            outputsize: "compact" (last 100 days) or "full" (20+ years)

        returns:
            list of dicts with historical data sorted by date descending
            format:
            [
                {
                    "date": "2024-12-05",
                    "open": 149.80,
                    "high": 151.00,
                    "low": 149.50,
                    "close": 150.25,
                    "volume": 50000000
                },
                ...
            ]
        """
        params = {
            "function": "TIME_SERIES_DAILY",
            "symbol": symbol.upper(),
            "outputsize": outputsize
        }

        data = self._make_request(params)

        if "Time Series (Daily)" not in data:
            logger.warning(f"no historical data for {symbol}")
            return None

        time_series = data["Time Series (Daily)"]

        prices = []
        for date_str, values in time_series.items():
            prices.append({
                "date": date_str,
                "open": float(values.get("1. open", 0)),
                "high": float(values.get("2. high", 0)),
                "low": float(values.get("3. low", 0)),
                "close": float(values.get("4. close", 0)),
                "volume": int(values.get("5. volume", 0))
            })

        prices.sort(key=lambda x: x["date"], reverse=True)
        return prices

    def search_symbol(self, keywords: str) -> Optional[List[Dict[str, Any]]]:
        """
        searches symbols by keywords.

        we call the SYMBOL_SEARCH endpoint to find assets
        that match the search terms.

        args:
            keywords: search terms (name or ticker)

        returns:
            list of matching assets
            format:
            [
                {
                    "symbol": "AAPL",
                    "name": "Apple Inc.",
                    "type": "Equity",
                    "region": "United States",
                    "currency": "USD"
                },
                ...
            ]
        """
        params = {
            "function": "SYMBOL_SEARCH",
            "keywords": keywords
        }

        data = self._make_request(params)

        if "bestMatches" not in data or not data["bestMatches"]:
            logger.info(f"no search results for '{keywords}'")
            return []

        matches = []
        for match in data["bestMatches"]:
            matches.append({
                "symbol": match.get("1. symbol", ""),
                "name": match.get("2. name", ""),
                "type": match.get("3. type", ""),
                "region": match.get("4. region", ""),
                "currency": match.get("8. currency", "USD")
            })

        return matches

    def close(self):
        """closes the http client."""
        self.client.close()


# usage example:
#
# with AlphaVantageClient() as client:
#     # get current price
#     quote = client.get_quote("AAPL")
#     if quote:
#         print(f"AAPL: ${quote['price']}")
#
#     # get historical data
#     prices = client.get_daily_prices("AAPL", outputsize="compact")
#     if prices:
#         print(f"last {len(prices)} days of data")
#
#     # search symbols
#     results = client.search_symbol("apple")
#     for result in results:
#         print(f"{result['symbol']} - {result['name']}")
