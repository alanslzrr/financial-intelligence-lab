"""frozen snapshot passed to every llm service.

we materialize *all* SQLAlchemy / ORM data into plain python here, before
any asyncio.to_thread dispatch. the services downstream never touch the db.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.ml.technical_indicators import TechnicalIndicators

logger = logging.getLogger(__name__)

TRADING_DAYS_PER_YEAR = 252


@dataclass(frozen=True) # this class is the metrics of the ticker
class TickerMetrics:
    sharpe: float
    max_drawdown: float
    downside_dev: float
    coverage_ratio: float  # non-NaN days / total portfolio window
    first_observation: datetime | None


@dataclass(frozen=True)
class Headline:
    title: str
    sentiment_score: float
    sentiment_label: str
    published_at: datetime | None


@dataclass(frozen=True)
class TechnicalSnapshot: # on this class we are storing the technical indicators of the ticker
    rsi_14: float | None
    macd: float | None
    macd_signal: float | None
    macd_histogram: float | None
    return_5d: float | None
    return_20d: float | None
    return_60d: float | None


@dataclass(frozen=True)
class FundamentalsSnapshot:
    pe_ratio: float | None
    forward_pe: float | None
    eps: float | None
    dividend_yield: float | None
    beta: float | None
    market_cap: float | None
    industry: str | None
    as_of: str | None


@dataclass(frozen=True)
class DecisionContext: # this class is the context of the decision orchestration
    portfolio_id: Any
    symbols: list[str]
    current_weights: dict[str, float]
    target_weights: dict[str, float]
    per_ticker_metrics: dict[str, TickerMetrics]
    sentiment: dict[str, float]
    prediction: dict[str, float]
    headlines_by_ticker: dict[str, list[Headline]]
    technicals_by_ticker: dict[str, TechnicalSnapshot]
    fundamentals_by_ticker: dict[str, FundamentalsSnapshot]
    sector_by_ticker: dict[str, str]
    sector_exposure: dict[str, float]
    max_weight_per_sector: float
    max_weight_per_asset: float
    global_sharpe: float | None
    constraint_violations: list[str] = field(default_factory=list)


def compute_per_ticker_metrics( # this function is used to compute the metrics of the tickers
    returns: pd.DataFrame,
    risk_free_rate: float = 0.02,
) -> dict[str, TickerMetrics]:
    """per-ticker risk metrics off the returns frame used by the optimizer."""
    total_rows = len(returns.index)
    if total_rows == 0:
        return {}

    out: dict[str, TickerMetrics] = {}
    rf_daily = risk_free_rate / TRADING_DAYS_PER_YEAR

    for symbol in returns.columns:
        series = returns[symbol].dropna()
        if series.empty:
            out[symbol] = TickerMetrics(
                sharpe=0.0,
                max_drawdown=0.0,
                downside_dev=0.0,
                coverage_ratio=0.0,
                first_observation=None,
            )
            continue

        mean_daily = float(series.mean())
        std_daily = float(series.std()) or 1e-9
        sharpe = (mean_daily - rf_daily) / std_daily * np.sqrt(TRADING_DAYS_PER_YEAR)

        cumulative = (1.0 + series).cumprod()
        running_max = cumulative.cummax()
        drawdown = cumulative / running_max - 1.0
        max_dd = float(drawdown.min())

        negative = series[series < 0.0]
        downside_dev = float(negative.std()) if not negative.empty else 0.0

        coverage = float(len(series)) / float(total_rows)
        first_obs = series.index[0]
        if hasattr(first_obs, "to_pydatetime"):
            first_obs = first_obs.to_pydatetime()

        out[symbol] = TickerMetrics(
            sharpe=float(sharpe),
            max_drawdown=max_dd,
            downside_dev=downside_dev,
            coverage_ratio=coverage,
            first_observation=first_obs if isinstance(first_obs, datetime) else None,
        )

    return out


def extract_headlines(radar) -> dict[str, list[Headline]]:
    """flatten the news radar into a {ticker: [Headline, ...]} dict.

    we only keep items tagged with a specific ticker; sector-level peer items
    are not attributed to a holding.
    """
    by_ticker: dict[str, list[Headline]] = {}
    items = list(radar.direct_ticker_news or []) + list(radar.top_alerts or []) 
    seen: set[tuple[str, str]] = set() 

    for item in items:
        ticker = (item.ticker or "").upper()
        if not ticker:
            continue
        key = (ticker, item.headline)
        if key in seen:
            continue
        seen.add(key)

        published = item.published_at
        if hasattr(published, "to_pydatetime"):
            published = published.to_pydatetime()

        by_ticker.setdefault(ticker, []).append(
            Headline(
                title=item.headline,
                sentiment_score=float(item.sentiment_score),
                sentiment_label=item.sentiment_label,
                published_at=published if isinstance(published, datetime) else None,
            )
        )

    return by_ticker


def compute_sector_exposure( # this function is used to compute the sector exposure of the portfolio
    weights: dict[str, float],
    sector_by_ticker: dict[str, str],
) -> dict[str, float]:
    exposure: dict[str, float] = {}
    for symbol, weight in weights.items():
        sector = sector_by_ticker.get(symbol.upper()) or "Unknown"
        exposure[sector] = exposure.get(sector, 0.0) + float(weight)
    return exposure


def compute_technicals( # this function is used to compute the technical indicators of the tickers
    ohlcv_frames: dict[str, pd.DataFrame],
) -> dict[str, TechnicalSnapshot]:
    """
    computes per-ticker technical indicators from OHLCV close prices.

    uses TechnicalIndicators which expects prices most-recent-first.
    returns are computed directly from the series (most recent last),
    taking the ratio of close[-1] over close[-n].
    """
    snapshots: dict[str, TechnicalSnapshot] = {}
    for symbol, frame in ohlcv_frames.items():
        closes = frame["close"].dropna().tolist()
        if not closes:
            snapshots[symbol] = TechnicalSnapshot(None, None, None, None, None, None, None)
            continue

        closes_newest_first = closes[::-1]
        rsi = TechnicalIndicators.calculate_rsi(closes_newest_first, period=14)
        macd_dict = TechnicalIndicators.calculate_macd(closes_newest_first)
        macd = macd_dict.get("macd") if macd_dict else None
        macd_signal = macd_dict.get("signal") if macd_dict else None
        macd_hist = macd_dict.get("histogram") if macd_dict else None

        def window_return(n: int) -> float | None:
            if len(closes) < n + 1:
                return None
            past = closes[-(n + 1)]
            if past == 0:
                return None
            return float(closes[-1] / past - 1.0)

        snapshots[symbol] = TechnicalSnapshot(
            rsi_14=rsi,
            macd=macd,
            macd_signal=macd_signal,
            macd_histogram=macd_hist,
            return_5d=window_return(5),
            return_20d=window_return(20),
            return_60d=window_return(60),
        )
    return snapshots


def load_fundamentals(
    fundamentals_path: Path,
    symbols: list[str],
) -> dict[str, FundamentalsSnapshot]:
    """
    reads the locally cached fundamentals.json and returns snapshots keyed
    by ticker. missing tickers get an empty snapshot (all None).

    we pass the file mtime as `as_of` so the llm can weigh freshness.
    """
    fundamentals: dict[str, FundamentalsSnapshot] = {}
    as_of: str | None = None
    raw: dict = {}

    if fundamentals_path.exists():
        try:
            raw = json.loads(fundamentals_path.read_text())
            mtime = datetime.fromtimestamp(fundamentals_path.stat().st_mtime)
            as_of = mtime.date().isoformat()
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("could not load fundamentals: %s", exc)
            raw = {}

    for symbol in symbols:
        data = raw.get(symbol.upper(), {}) if isinstance(raw, dict) else {}
        fundamentals[symbol] = FundamentalsSnapshot(
            pe_ratio=_safe_float(data.get("pe_ratio")),
            forward_pe=_safe_float(data.get("forward_pe")),
            eps=_safe_float(data.get("eps")),
            dividend_yield=_safe_float(data.get("dividend_yield")),
            beta=_safe_float(data.get("beta")),
            market_cap=_safe_float(data.get("market_cap")),
            industry=(data.get("industry") if isinstance(data.get("industry"), str) else None),
            as_of=as_of,
        )
    return fundamentals


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if np.isnan(result) or np.isinf(result):
        return None
    return result
