"""per-ticker snapshot builder for the opportunity scout.

we take a list of tickers and build one TickerFeatures per ticker. the
snapshot has every piece of data the scoring engine needs (technicals,
predictions, sentiment, fundamentals, news, freshness) plus coverage
flags so the service can decide later if the ticker is usable.

the rules are strict on purpose:
    - a ticker with no usable price history is flagged `dropped` and
      excluded from the ranking entirely.
    - a ticker with less than ~6 months of history is flagged `degraded`
      — we keep it, but the scorer raises the bar for a buy label and
      the confidence formula subtracts a small penalty.
    - signals the user turned off are skipped; we return None for those
      fields so the caller knows the zero is not a real score.
    - freshness is measured in days since the last observation. the
      scorer uses this to penalize stale tickers.
"""
from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

import pandas as pd
from sqlalchemy.orm import Session

from app.core.paths import DATASETS_ROOT
from app.ml.price_predictor import PricePredictor
from app.ml.technical_indicators import TechnicalIndicators
from app.services.data_loader import load_ohlcv_frame
from app.services.market_service import MarketDataService
from app.services.sector_resolver import SectorResolver
from app.services.sentiment_service import SentimentService


logger = logging.getLogger(__name__)

TRADING_DAYS_PER_YEAR = 252
MIN_HISTORY_DAYS = 60          # below this we drop the ticker entirely
DEGRADED_HISTORY_DAYS = 120    # between MIN and this we flag it as degraded
MAX_HEADLINES = 5


@dataclass
class TickerFeatures:
    """internal, richer version of the response-level TickerSnapshot.

    we keep both because the score engine needs numpy-friendly fields
    (returns series, raw prices) that we do not want to send over http.
    """

    symbol: str
    sector: Optional[str]

    # raw series for reuse by the scorer
    closes: list[float] = field(default_factory=list)
    returns: list[float] = field(default_factory=list)

    # price-derived metrics
    current_price: Optional[float] = None
    return_5d: Optional[float] = None
    return_20d: Optional[float] = None
    return_60d: Optional[float] = None

    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None

    volatility_annualized: Optional[float] = None  # stdev of daily returns * sqrt(252)
    max_drawdown: Optional[float] = None
    sharpe_annualized: Optional[float] = None

    # prediction
    predicted_return_5d: Optional[float] = None
    prediction_confidence: Optional[float] = None
    prediction_source: Optional[str] = None

    # sentiment + news
    sentiment_score: Optional[float] = None
    sentiment_label: Optional[str] = None
    sentiment_source: Optional[str] = None
    news_count: int = 0
    headlines: list[dict] = field(default_factory=list)

    # fundamentals
    pe_ratio: Optional[float] = None
    forward_pe: Optional[float] = None
    eps: Optional[float] = None
    dividend_yield: Optional[float] = None
    beta: Optional[float] = None
    market_cap: Optional[float] = None

    # freshness / coverage
    data_coverage_days: int = 0
    freshness_days: Optional[int] = None
    as_of: Optional[date] = None
    degraded: bool = False
    dropped: bool = False  # true when we cannot use the ticker at all

    def to_snapshot_dict(self) -> dict:
        """lightweight json-serializable view used for persistence."""
        return {
            "symbol": self.symbol,
            "sector": self.sector,
            "as_of": self.as_of.isoformat() if self.as_of else None,
            "current_price": self.current_price,
            "return_5d": self.return_5d,
            "return_20d": self.return_20d,
            "return_60d": self.return_60d,
            "rsi_14": self.rsi_14,
            "macd": self.macd,
            "macd_signal": self.macd_signal,
            "macd_histogram": self.macd_histogram,
            "volatility_annualized": self.volatility_annualized,
            "max_drawdown": self.max_drawdown,
            "sharpe_annualized": self.sharpe_annualized,
            "beta": self.beta,
            "predicted_return_5d": self.predicted_return_5d,
            "prediction_confidence": self.prediction_confidence,
            "prediction_source": self.prediction_source,
            "sentiment_score": self.sentiment_score,
            "sentiment_label": self.sentiment_label,
            "sentiment_source": self.sentiment_source,
            "news_count": self.news_count,
            "headlines": self.headlines,
            "pe_ratio": self.pe_ratio,
            "forward_pe": self.forward_pe,
            "eps": self.eps,
            "dividend_yield": self.dividend_yield,
            "market_cap": self.market_cap,
            "data_coverage_days": self.data_coverage_days,
            "freshness_days": self.freshness_days,
            "degraded": self.degraded,
        }


class OpportunityFeatureBuilder:
    """builds one TickerFeatures per symbol.

    signal toggles (use_sentiment, use_prediction, ...) let the caller
    skip expensive steps the user does not want. we still read price
    history for every ticker because technicals and risk are mandatory.
    """

    def __init__(
        self,
        db: Session,
        *,
        use_prediction: bool = True,
        use_sentiment: bool = True,
        use_fundamentals: bool = True,
        use_news: bool = True,
    ) -> None:
        self.db = db
        self.use_prediction = use_prediction
        self.use_sentiment = use_sentiment
        self.use_fundamentals = use_fundamentals
        self.use_news = use_news

        self.market_service = MarketDataService(db)
        self.sentiment_service = SentimentService(db) if (use_sentiment or use_news) else None
        self.price_predictor = PricePredictor() if use_prediction else None
        self.sector_resolver = SectorResolver()

        self._fundamentals_raw: dict | None = None
        self._fundamentals_as_of: str | None = None

    # entry point ----------------------------------------------------------
    def build_all(self, symbols: list[str]) -> list[TickerFeatures]:
        """returns one TickerFeatures per symbol, in the same order."""
        out: list[TickerFeatures] = []
        for symbol in symbols:
            try:
                features = self._build_one(symbol.upper())
            except Exception as exc:
                # we never let one bad ticker kill the whole scout run.
                logger.warning("feature build failed for %s: %s", symbol, exc)
                features = TickerFeatures(symbol=symbol.upper(), sector=None, dropped=True)
            out.append(features)
        return out

    # one ticker -----------------------------------------------------------
    def _build_one(self, symbol: str) -> TickerFeatures:
        feats = TickerFeatures(
            symbol=symbol,
            sector=self.sector_resolver.get_sector_sync(symbol),
        )

        frame = load_ohlcv_frame(symbol, self.market_service, days=400)
        if frame.empty or len(frame) < MIN_HISTORY_DAYS:
            feats.dropped = True
            feats.data_coverage_days = int(len(frame))
            return feats

        closes = frame["close"].dropna().astype(float).tolist()
        feats.closes = closes
        feats.data_coverage_days = len(closes)

        # freshness (days since the last row in the frame)
        try:
            last_ts = frame.index[-1]
            if hasattr(last_ts, "to_pydatetime"):
                last_ts = last_ts.to_pydatetime()
            if isinstance(last_ts, datetime):
                feats.as_of = last_ts.date()
                feats.freshness_days = max(0, (date.today() - feats.as_of).days)
        except Exception:
            # bad index is not fatal, we just lose the freshness column.
            feats.freshness_days = None

        feats.current_price = closes[-1]

        # technicals expect most-recent-first order
        closes_rev = closes[::-1]
        feats.rsi_14 = TechnicalIndicators.calculate_rsi(closes_rev, period=14)
        macd = TechnicalIndicators.calculate_macd(closes_rev)
        if macd:
            feats.macd = macd.get("macd")
            feats.macd_signal = macd.get("signal")
            feats.macd_histogram = macd.get("histogram")

        feats.return_5d = _window_return(closes, 5)
        feats.return_20d = _window_return(closes, 20)
        feats.return_60d = _window_return(closes, 60)

        # daily returns series for volatility / drawdown / sharpe
        returns_series = pd.Series(closes).pct_change().dropna()
        feats.returns = returns_series.tolist()

        if not returns_series.empty:
            std_daily = float(returns_series.std())
            mean_daily = float(returns_series.mean())
            feats.volatility_annualized = std_daily * math.sqrt(TRADING_DAYS_PER_YEAR) if std_daily > 0 else 0.0
            if std_daily > 0:
                # we use a flat 2% risk-free rate, matching the rebalancer
                feats.sharpe_annualized = (
                    (mean_daily - 0.02 / TRADING_DAYS_PER_YEAR) / std_daily
                ) * math.sqrt(TRADING_DAYS_PER_YEAR)
            feats.max_drawdown = _max_drawdown_from_returns(returns_series)

        # mark as degraded if we do not have enough history for a full year
        feats.degraded = feats.data_coverage_days < DEGRADED_HISTORY_DAYS

        # prediction ------------------------------------------------------
        if self.use_prediction and self.price_predictor is not None:
            try:
                prediction = self.price_predictor.predict_return(symbol, frame)
                feats.predicted_return_5d = float(prediction.predicted_return_5d)
                feats.prediction_source = prediction.source
                # rmse already expresses the error scale; we turn it into a
                # 0..1 confidence the same way the prediction router does.
                rmse = float(prediction.rmse or 0.0)
                feats.prediction_confidence = max(0.0, min(1.0, 1.0 - rmse / 0.25))
            except Exception as exc:
                logger.debug("prediction failed for %s: %s", symbol, exc)

        # sentiment + news -----------------------------------------------
        if (self.use_sentiment or self.use_news) and self.sentiment_service is not None:
            try:
                sentiment = self.sentiment_service.get_symbol_sentiment_sync(symbol, limit=MAX_HEADLINES)
                if self.use_sentiment:
                    feats.sentiment_score = float(sentiment.overall_score)
                    feats.sentiment_label = sentiment.overall_label
                    feats.sentiment_source = sentiment.data_source
                if self.use_news:
                    feats.news_count = int(sentiment.news_count)
                    feats.headlines = [
                        {
                            "title": item.headline,
                            "url": item.url,
                            "source": item.source,
                            "sentiment_score": float(item.sentiment_score or 0.0),
                            "sentiment_label": item.sentiment_label,
                            "published_at": item.published_at.isoformat()
                            if item.published_at
                            else None,
                        }
                        for item in (sentiment.items or [])[:MAX_HEADLINES]
                    ]
            except Exception as exc:
                logger.debug("sentiment failed for %s: %s", symbol, exc)

        # fundamentals ---------------------------------------------------
        if self.use_fundamentals:
            fund = self._fundamentals_for(symbol)
            if fund:
                feats.pe_ratio = _safe_float(fund.get("pe_ratio"))
                feats.forward_pe = _safe_float(fund.get("forward_pe"))
                feats.eps = _safe_float(fund.get("eps"))
                feats.dividend_yield = _safe_float(fund.get("dividend_yield"))
                feats.beta = _safe_float(fund.get("beta"))
                feats.market_cap = _safe_float(fund.get("market_cap"))

        return feats

    # fundamentals json (loaded lazily and cached for the lifetime of
    # this builder instance) ------------------------------------------
    def _fundamentals_for(self, symbol: str) -> dict:
        if self._fundamentals_raw is None:
            path = DATASETS_ROOT / "fundamentals" / "fundamentals.json"
            try:
                self._fundamentals_raw = json.loads(path.read_text()) if path.exists() else {}
                if path.exists():
                    mtime = datetime.fromtimestamp(path.stat().st_mtime)
                    self._fundamentals_as_of = mtime.date().isoformat()
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("could not load fundamentals.json: %s", exc)
                self._fundamentals_raw = {}
        return self._fundamentals_raw.get(symbol, {})


# --- helpers -----------------------------------------------------------


def _window_return(closes: list[float], window: int) -> Optional[float]:
    """price return over the last `window` observations.

    closes is ordered oldest -> newest; we take the ratio of the last
    close over the close `window` steps back.
    """
    if len(closes) <= window:
        return None
    past = closes[-(window + 1)]
    if past == 0:
        return None
    return float(closes[-1] / past - 1.0)


def _max_drawdown_from_returns(returns: pd.Series) -> float:
    """standard peak-to-trough drawdown on the cumulative return curve.

    returns a value in [-1, 0]. we keep the sign so the scorer can
    simply penalize negative values.
    """
    if returns.empty:
        return 0.0
    cumulative = (1.0 + returns).cumprod()
    running_max = cumulative.cummax()
    drawdown = cumulative / running_max - 1.0
    return float(drawdown.min())


def _safe_float(value) -> Optional[float]:
    """convert fundamentals fields to float, tolerating null/nan/inf."""
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(out) or math.isinf(out):
        return None
    return out
