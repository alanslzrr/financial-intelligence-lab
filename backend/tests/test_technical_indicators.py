"""Indicators computed from closing prices, most recent first."""
from __future__ import annotations

import numpy as np
import pytest

from app.ml.technical_indicators import TechnicalIndicators

RISING = [float(price) for price in range(140, 100, -1)]  # most recent first
FALLING = RISING[::-1]


def test_rsi_reads_the_series_from_newest_to_oldest():
    assert TechnicalIndicators.calculate_rsi(RISING) == pytest.approx(100.0)
    assert TechnicalIndicators.calculate_rsi(FALLING) == pytest.approx(0.0)
    assert TechnicalIndicators.calculate_rsi([101.0, 100.0] * 10) == pytest.approx(50.0)


def test_trend_and_macd_agree_on_direction():
    assert TechnicalIndicators.analyze_trend(RISING) == "alcista"
    assert TechnicalIndicators.analyze_trend(FALLING) == "bajista"
    assert TechnicalIndicators.analyze_trend([100.0] * 30) == "lateral"
    assert TechnicalIndicators.calculate_macd(RISING)["macd"] > 0
    assert TechnicalIndicators.calculate_macd(FALLING)["macd"] < 0


def test_short_series_return_no_value():
    assert TechnicalIndicators.calculate_rsi(RISING[:14]) is None
    assert TechnicalIndicators.calculate_macd(RISING[:34]) is None
    assert TechnicalIndicators.calculate_volatility(RISING[:30]) is None
    assert TechnicalIndicators.calculate_bollinger_bands(RISING[:19]) is None
    assert TechnicalIndicators.calculate_moving_averages(RISING) == {20: pytest.approx(130.5)}


def test_volatility_only_covers_the_requested_period():
    rng = np.random.default_rng(1)
    calm = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, size=31)))
    turbulent = calm[0] * np.exp(np.cumsum(rng.normal(0, 0.05, size=100)))
    newest_first = [*calm[::-1], *turbulent]

    recent_only = TechnicalIndicators.calculate_volatility(list(calm[::-1]), period=30)

    assert TechnicalIndicators.calculate_volatility(newest_first, period=30) == pytest.approx(recent_only)


def test_summary_uses_the_first_price_as_the_current_one():
    summary = TechnicalIndicators.calculate_all_indicators(RISING)

    assert summary["current_price"] == 140.0
    assert summary["price_change_30d"] == pytest.approx((140 / 111 - 1) * 100)
    assert summary["trend"] == "alcista"
