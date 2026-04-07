"""sector resolver: ticker -> sector mapping for the portfolio news radar.

priority order:
1. in-process cache (set on first lookup)
2. experiment metadata json (universe[ticker]["sector"])
3. fundamentals.json fallback
4. yfinance live lookup (cached after first hit)

the same JSON sources are already used by PortfolioOptimizer; we replicate the
loading logic here to keep the radar decoupled from the optimizer module.
"""
from __future__ import annotations

import asyncio
import json
import logging
from threading import Lock

from app.core.paths import DATASETS_ROOT


logger = logging.getLogger(__name__)


class SectorResolver:
    _shared_lock = Lock()
    _shared_cache: dict[str, str] = {}
    _shared_json_map: dict[str, str] | None = None

    def __init__(self) -> None:
        # all instances share the same caches: yfinance is expensive and the
        # JSON map is identical for the whole process.
        with SectorResolver._shared_lock:
            if SectorResolver._shared_json_map is None:
                SectorResolver._shared_json_map = self._load_json_map()

    @property
    def _json_map(self) -> dict[str, str]:
        return SectorResolver._shared_json_map or {}

    @staticmethod
    def _load_json_map() -> dict[str, str]:
        metadata_path = DATASETS_ROOT / "metadata" / "experiment_metadata.json"
        fundamentals_path = DATASETS_ROOT / "fundamentals" / "fundamentals.json"

        mapping: dict[str, str] = {}

        if metadata_path.exists():
            try:
                metadata = json.loads(metadata_path.read_text())
                universe = metadata.get("universe", {})
                for ticker, info in universe.items():
                    sector = info.get("sector") if isinstance(info, dict) else None
                    if sector:
                        mapping[ticker.upper()] = str(sector)
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("could not load experiment metadata: %s", exc)

        if fundamentals_path.exists():
            try:
                fundamentals = json.loads(fundamentals_path.read_text())
                for ticker, info in fundamentals.items():
                    if ticker.upper() in mapping:
                        continue
                    sector = info.get("sector") if isinstance(info, dict) else None
                    if sector:
                        mapping[ticker.upper()] = str(sector)
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("could not load fundamentals.json: %s", exc)

        return mapping

    def full_map(self) -> dict[str, str]:
        """returns the static ticker->sector mapping derived from JSON sources.

        this is what the radar uses to pick "sector peers": tickers known to
        belong to a given sector regardless of whether the user holds them.
        """
        return dict(self._json_map)

    def get_sector_sync(self, symbol: str) -> str | None:
        symbol_upper = symbol.upper()
        cached = SectorResolver._shared_cache.get(symbol_upper)
        if cached is not None:
            return cached or None

        json_value = self._json_map.get(symbol_upper)
        if json_value:
            SectorResolver._shared_cache[symbol_upper] = json_value
            return json_value

        return None

    async def get_sector(self, symbol: str) -> str | None:
        """resolves a sector with yfinance fallback when the JSON map misses.

        the yfinance call is wrapped in asyncio.to_thread because the library
        is synchronous. results (including misses) are cached in memory so the
        same unknown ticker is not retried within the process lifetime.
        """
        symbol_upper = symbol.upper()
        cached = SectorResolver._shared_cache.get(symbol_upper)
        if cached is not None:
            return cached or None

        json_value = self._json_map.get(symbol_upper)
        if json_value:
            SectorResolver._shared_cache[symbol_upper] = json_value
            return json_value

        sector = await asyncio.to_thread(self._lookup_yfinance, symbol_upper)
        # cache empty string for misses to avoid retrying
        SectorResolver._shared_cache[symbol_upper] = sector or ""
        return sector

    @staticmethod
    def _lookup_yfinance(symbol: str) -> str | None:
        try:
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            info = getattr(ticker, "info", None) or {}
            sector = info.get("sector")
            return str(sector) if sector else None
        except Exception as exc:
            logger.debug("yfinance sector lookup failed for %s: %s", symbol, exc)
            return None
