from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.core.paths import DATASETS_ROOT


PRICE_DATASET_ROOT = DATASETS_ROOT / "prices"


def price_records_to_frame(records: list[dict] | None) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

    frame = pd.DataFrame(records)
    frame.columns = [str(column).lower() for column in frame.columns]
    if "date" not in frame.columns:
        raise ValueError("price records must include a date column")

    frame["date"] = pd.to_datetime(frame["date"], utc=False)
    frame = frame.sort_values("date").set_index("date")
    return frame


def load_cached_price_frame(symbol: str) -> pd.DataFrame:
    path = PRICE_DATASET_ROOT / f"{symbol.upper()}.csv"
    if not path.exists():
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

    frame = pd.read_csv(path)
    frame.columns = [str(column).lower() for column in frame.columns]
    frame["date"] = pd.to_datetime(frame["date"], utc=False)
    frame = frame.sort_values("date").set_index("date")
    return frame


def load_ohlcv_frame(symbol: str, market_service=None, days: int = 400) -> pd.DataFrame:
    records = None
    if market_service is not None:
        try:
            records = market_service.get_historical_prices(symbol, days=days)
        except Exception:
            records = None

    frame = price_records_to_frame(records)
    if frame.empty:
        frame = load_cached_price_frame(symbol)

    if days > 0 and not frame.empty:
        frame = frame.tail(days)

    return frame
