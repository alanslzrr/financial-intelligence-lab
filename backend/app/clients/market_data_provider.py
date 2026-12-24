"""
market data provider with fallback and circuit breaker.

we try alpha vantage first (primary), and if it fails (rate limit, error,
no data), we fall back to twelve data. when a provider fails, we skip it
for 30 minutes so we dont waste time on requests we know will fail.

the caller does not need to know which provider answered because both
return the same contract.
"""
import logging
import time
from typing import Optional, Dict, List, Any

from app.clients.alpha_vantage_client import AlphaVantageClient
from app.clients.twelve_data_client import TwelveDataClient
from app.core.config import settings


logger = logging.getLogger(__name__)

# how long to skip a provider after it fails (seconds)
CIRCUIT_BREAKER_COOLDOWN = 30 * 60  # 30 minutes


class MarketDataProvider:
    """
    wraps alpha vantage and twelve data behind a single interface.
    tries each provider in order and returns the first successful result.

    uses a simple circuit breaker: when a provider fails, we mark the
    timestamp and skip it until the cooldown expires. this avoids wasting
    ~400ms per request on a provider we know is rate-limited.
    """

    # class-level state so it survives across service instances
    _av_failed_at: float = 0
    _td_failed_at: float = 0
    _instance: Optional["MarketDataProvider"] = None

    def __new__(cls):
        """singleton so we dont create new http clients on every request."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self._av = AlphaVantageClient() if settings.ALPHA_VANTAGE_API_KEY else None
        self._td = TwelveDataClient() if settings.TWELVE_DATA_API_KEY else None

        providers = []
        if self._av:
            providers.append("alpha_vantage")
        if self._td:
            providers.append("twelve_data")
        logger.info(f"market data providers initialized: {providers}")

    def _av_available(self) -> bool:
        if not self._av:
            return False
        if MarketDataProvider._av_failed_at > 0:
            elapsed = time.time() - MarketDataProvider._av_failed_at
            if elapsed < CIRCUIT_BREAKER_COOLDOWN:
                return False
            # cooldown expired, reset
            MarketDataProvider._av_failed_at = 0
        return True

    def _td_available(self) -> bool:
        if not self._td:
            return False
        if MarketDataProvider._td_failed_at > 0:
            elapsed = time.time() - MarketDataProvider._td_failed_at
            if elapsed < CIRCUIT_BREAKER_COOLDOWN:
                return False
            MarketDataProvider._td_failed_at = 0
        return True

    def _mark_av_failed(self):
        MarketDataProvider._av_failed_at = time.time()
        logger.warning("alpha vantage circuit breaker opened (skipping for 30 min)")

    def _mark_td_failed(self):
        MarketDataProvider._td_failed_at = time.time()
        logger.warning("twelve data circuit breaker opened (skipping for 30 min)")

    def get_quote(self, symbol: str) -> Optional[Dict[str, Any]]:
        """gets current quote, trying each available provider in order."""
        if self._av_available():
            try:
                result = self._av.get_quote(symbol)
                if result and result.get("price", 0) > 0:
                    return result
            except Exception as e:
                logger.warning(f"alpha vantage quote failed for {symbol}: {e}")
                if "rate limit" in str(e).lower():
                    self._mark_av_failed()

        if self._td_available():
            try:
                result = self._td.get_quote(symbol)
                if result and result.get("price", 0) > 0:
                    return result
            except Exception as e:
                logger.warning(f"twelve data quote failed for {symbol}: {e}")
                if "429" in str(e):
                    self._mark_td_failed()

        return None

    def get_daily_prices(
        self, symbol: str, outputsize: str = "compact"
    ) -> Optional[List[Dict[str, Any]]]:
        """gets daily ohlcv, trying each available provider in order."""
        if self._av_available():
            try:
                result = self._av.get_daily_prices(symbol, outputsize)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"alpha vantage daily prices failed for {symbol}: {e}")
                if "rate limit" in str(e).lower():
                    self._mark_av_failed()

        if self._td_available():
            try:
                result = self._td.get_daily_prices(symbol, outputsize)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"twelve data daily prices failed for {symbol}: {e}")
                if "429" in str(e):
                    self._mark_td_failed()

        return None

    def search_symbol(self, keywords: str) -> List[Dict[str, Any]]:
        """searches symbols, trying each available provider in order."""
        if self._av_available():
            try:
                result = self._av.search_symbol(keywords)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"alpha vantage search failed for '{keywords}': {e}")
                if "rate limit" in str(e).lower():
                    self._mark_av_failed()

        if self._td_available():
            try:
                result = self._td.search_symbol(keywords)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"twelve data search failed for '{keywords}': {e}")
                if "429" in str(e):
                    self._mark_td_failed()

        return []

    def close(self):
        if self._av:
            self._av.close()
        if self._td:
            self._td.close()
