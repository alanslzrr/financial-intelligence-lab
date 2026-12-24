"""
technical indicators processor.

we calculate common technical indicators used in financial analysis:
- rsi (relative strength index)
- macd (moving average convergence divergence)
- simple and exponential moving averages
- volatility
- bollinger bands

we use these indicators to feed ai-generated analysis.
"""
import logging
from typing import List, Dict, Any, Optional
from decimal import Decimal
import pandas as pd
import numpy as np


logger = logging.getLogger(__name__)


class TechnicalIndicators:
    """
    technical indicators processor.

    we calculate technical indicators from historical price data.
    we use pandas and numpy for efficient calculations.
    """

    @staticmethod
    def calculate_rsi(prices: List[float], period: int = 14) -> Optional[float]:
        """
        calculates the relative strength index (rsi).

        rsi measures the magnitude of recent price changes to evaluate
        overbought or oversold conditions.

        how we read it:
        - rsi > 70: overbought (possible correction)
        - rsi < 30: oversold (possible bounce)
        - rsi ~ 50: neutral

        args:
            prices: list of closing prices (most recent first)
            period: calculation period (default 14 days)

        returns:
            rsi value (0-100) or none if not enough data
        """
        if len(prices) < period + 1:
            logger.warning(f"insuficientes datos para calcular rsi (necesita {period + 1}, tiene {len(prices)})")
            return None

        try:
            # convert to pandas series (reverse to get chronological order)
            prices_series = pd.Series(prices[::-1])

            # calculate price changes
            delta = prices_series.diff()

            # separate gains and losses
            gain = delta.where(delta > 0, 0)
            loss = -delta.where(delta < 0, 0)

            # calculate rolling averages of gains and losses
            avg_gain = gain.rolling(window=period).mean()
            avg_loss = loss.rolling(window=period).mean()

            # calculate rs (relative strength)
            rs = avg_gain / avg_loss

            # calculate rsi
            rsi = 100 - (100 / (1 + rs))

            # return the most recent value
            return float(rsi.iloc[-1])

        except Exception as e:
            logger.error(f"error calculando rsi: {e}")
            return None

    @staticmethod
    def calculate_macd(
        prices: List[float],
        fast_period: int = 12,
        slow_period: int = 26,
        signal_period: int = 9
    ) -> Optional[Dict[str, float]]:
        """
        calculates the moving average convergence divergence (macd).

        macd shows the relationship between two exponential moving averages.

        how we read it:
        - macd > signal: bullish momentum
        - macd < signal: bearish momentum
        - macd/signal crossover: buy/sell signal

        args:
            prices: list of closing prices (most recent first)
            fast_period: fast ema period (default 12)
            slow_period: slow ema period (default 26)
            signal_period: signal line period (default 9)

        returns:
            dict with macd, signal and histogram or none
        """
        if len(prices) < slow_period + signal_period:
            logger.warning(f"insuficientes datos para calcular macd")
            return None

        try:
            # convert to pandas series (reverse order)
            prices_series = pd.Series(prices[::-1])

            # calculate emas
            ema_fast = prices_series.ewm(span=fast_period, adjust=False).mean()
            ema_slow = prices_series.ewm(span=slow_period, adjust=False).mean()

            # calculate macd line
            macd_line = ema_fast - ema_slow

            # calculate signal line (ema of the macd)
            signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()

            # calculate histogram (difference between macd and signal)
            histogram = macd_line - signal_line

            return {
                "macd": float(macd_line.iloc[-1]),
                "signal": float(signal_line.iloc[-1]),
                "histogram": float(histogram.iloc[-1])
            }

        except Exception as e:
            logger.error(f"error calculando macd: {e}")
            return None

    @staticmethod
    def calculate_moving_averages(
        prices: List[float],
        periods: List[int] = [20, 50, 200]
    ) -> Dict[int, float]:
        """
        calculates simple moving averages (sma).

        moving averages smooth out price data to identify trends.

        how we read them:
        - price > ma: bullish trend
        - price < ma: bearish trend
        - golden cross (ma50 crosses above ma200): strong bullish signal
        - death cross (ma50 crosses below ma200): strong bearish signal

        args:
            prices: list of closing prices (most recent first)
            periods: periods to calculate (default [20, 50, 200])

        returns:
            dict {period: ma_value}
        """
        prices_series = pd.Series(prices[::-1])

        mas = {}
        for period in periods:
            if len(prices) >= period:
                ma = prices_series.rolling(window=period).mean()
                mas[period] = float(ma.iloc[-1])
            else:
                logger.warning(f"insuficientes datos para ma{period}")

        return mas

    @staticmethod
    def calculate_volatility(prices: List[float], period: int = 30) -> Optional[float]:
        """
        calculates historical volatility (standard deviation of returns).

        volatility measures how spread out the returns are.
        high volatility means more risk but also more potential.

        args:
            prices: list of closing prices (most recent first)
            period: calculation period (default 30 days)

        returns:
            annualized volatility (%) or none
        """
        if len(prices) < period + 1:
            return None

        try:
            prices_series = pd.Series(prices[::-1])

            # calculate log returns
            returns = np.log(prices_series / prices_series.shift(1))

            # calculate standard deviation of the last `period` returns
            volatility = returns.tail(period).std()

            # annualize (assuming 252 trading days)
            annualized_volatility = volatility * np.sqrt(252) * 100

            return float(annualized_volatility)

        except Exception as e:
            logger.error(f"error calculando volatilidad: {e}")
            return None

    @staticmethod
    def calculate_bollinger_bands(
        prices: List[float],
        period: int = 20,
        std_dev: float = 2.0
    ) -> Optional[Dict[str, float]]:
        """
        calculates bollinger bands.

        the bands show volatility and overbought/oversold levels.

        how we read them:
        - price near upper band: possibly overbought
        - price near lower band: possibly oversold
        - narrow bands: low volatility, breakout might be coming
        - wide bands: high volatility

        args:
            prices: list of closing prices (most recent first)
            period: moving average period (default 20)
            std_dev: number of standard deviations (default 2)

        returns:
            dict with upper, middle, lower or none
        """
        if len(prices) < period:
            return None

        try:
            prices_series = pd.Series(prices[::-1])

            # calculate moving average (middle band)
            middle_band = prices_series.rolling(window=period).mean()

            # calculate standard deviation
            std = prices_series.rolling(window=period).std()

            # calculate upper and lower bands
            upper_band = middle_band + (std * std_dev)
            lower_band = middle_band - (std * std_dev)

            return {
                "upper": float(upper_band.iloc[-1]),
                "middle": float(middle_band.iloc[-1]),
                "lower": float(lower_band.iloc[-1])
            }

        except Exception as e:
            logger.error(f"error calculando bandas de bollinger: {e}")
            return None

    @staticmethod
    def analyze_trend(prices: List[float], period: int = 20) -> str:
        """
        analyzes the overall price trend.

        we compare the current price with the moving average to determine the trend.

        args:
            prices: list of closing prices (most recent first)
            period: period for analysis (default 20)

        returns:
            "alcista", "bajista" or "lateral"
        """
        if len(prices) < period:
            return "desconocido"

        current_price = prices[0]
        ma = TechnicalIndicators.calculate_moving_averages(prices, [period])

        if not ma:
            return "desconocido"

        ma_value = ma[period]

        # calculate percentage difference
        diff_percent = ((current_price - ma_value) / ma_value) * 100

        if diff_percent > 2:
            return "alcista"
        elif diff_percent < -2:
            return "bajista"
        else:
            return "lateral"

    @staticmethod
    def calculate_all_indicators(
        prices: List[float]
    ) -> Dict[str, Any]:
        """
        calculates all available indicators at once.

        this is a convenience method that runs every indicator
        and returns a complete dict.

        args:
            prices: list of closing prices (most recent first)

        returns:
            dict with all calculated indicators
        """
        indicators = {
            "rsi": TechnicalIndicators.calculate_rsi(prices),
            "macd": TechnicalIndicators.calculate_macd(prices),
            "moving_averages": TechnicalIndicators.calculate_moving_averages(prices),
            "volatility": TechnicalIndicators.calculate_volatility(prices),
            "bollinger_bands": TechnicalIndicators.calculate_bollinger_bands(prices),
            "trend": TechnicalIndicators.analyze_trend(prices),
            "current_price": prices[0] if prices else None,
            "price_change_30d": ((prices[0] / prices[29]) - 1) * 100 if len(prices) >= 30 else None
        }

        return indicators


# usage example:
#
# prices = [150.0, 149.5, 151.2, 148.9, ...]  # most recent first
#
# # calculate a single indicator
# rsi = TechnicalIndicators.calculate_rsi(prices)
# print(f"RSI: {rsi:.2f}")
#
# # calculate all indicators
# indicators = TechnicalIndicators.calculate_all_indicators(prices)
# print(f"Trend: {indicators['trend']}")
# print(f"Volatility: {indicators['volatility']:.2f}%")
