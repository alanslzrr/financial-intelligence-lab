from __future__ import annotations

import logging
from typing import Iterable

import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)


MACRO_COLUMNS = [
    "DFF",
    "DGS10",
    "DGS2",
    "VIXCLS",
    "DTWEXBGS",
    "CPIAUCSL",
    "UNRATE",
    "T10Y2Y",
]


def _prepare_frame(df: pd.DataFrame) -> pd.DataFrame:
    frame = df.copy()
    frame.columns = [str(col).lower() for col in frame.columns]

    if "date" in frame.columns:
        frame["date"] = pd.to_datetime(frame["date"], utc=False)
        frame = frame.sort_values("date").set_index("date")
    else:
        frame.index = pd.to_datetime(frame.index, utc=False)
        frame = frame.sort_index()

    required = {"open", "high", "low", "close", "volume"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing OHLCV columns: {sorted(missing)}")

    return frame


def _prepare_macro(macro: pd.DataFrame | None, index: pd.Index) -> pd.DataFrame | None:
    if macro is None:
        return None

    frame = macro.copy()
    frame.columns = [str(col).upper() for col in frame.columns]

    if "DATE" in frame.columns:
        frame["DATE"] = pd.to_datetime(frame["DATE"], utc=False)
        frame = frame.sort_values("DATE").set_index("DATE")
    else:
        frame.index = pd.to_datetime(frame.index, utc=False)
        frame = frame.sort_index()

    available = [column for column in MACRO_COLUMNS if column in frame.columns]
    if not available:
        return None

    frame = frame[available].reindex(index).ffill()
    # names match the contract written by notebook 02 (macro_DFF, macro_DGS10, …)
    frame.columns = [f"macro_{column}" for column in frame.columns]
    return frame


def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def compute_macd(
    close: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> pd.DataFrame:
    ema_fast = close.ewm(span=fast_period, min_periods=fast_period).mean()
    ema_slow = close.ewm(span=slow_period, min_periods=slow_period).mean()
    macd = ema_fast - ema_slow
    signal = macd.ewm(span=signal_period, min_periods=signal_period).mean()
    histogram = macd - signal
    return pd.DataFrame(
        {
            "macd": macd,
            "macd_signal": signal,
            "macd_hist": histogram,
        },
        index=close.index,
    )


def compute_bollinger_bands(
    close: pd.Series,
    window: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    middle = close.rolling(window=window, min_periods=window).mean()
    std = close.rolling(window=window, min_periods=window).std()
    upper = middle + num_std * std
    lower = middle - num_std * std
    width = (upper - lower) / middle.replace(0, np.nan)
    pct_b = (close - lower) / (upper - lower).replace(0, np.nan)
    return pd.DataFrame(
        {
            "bb_pct_b": pct_b,
            "bb_width": width,
        },
        index=close.index,
    )


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high_low = df["high"] - df["low"]
    high_close = (df["high"] - df["close"].shift(1)).abs()
    low_close = (df["low"] - df["close"].shift(1)).abs()
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return true_range.ewm(alpha=1 / period, min_periods=period).mean()


def compute_obv(df: pd.DataFrame) -> pd.Series:
    direction = np.sign(df["close"].diff()).fillna(0)
    return (direction * df["volume"]).cumsum()


def build_features(
    df: pd.DataFrame,
    macro: pd.DataFrame | None = None,
    include_target: bool = True,
) -> pd.DataFrame:
    """build the feature matrix for one ticker.

    With ``include_target=True`` (default, training) the last HORIZON rows get
    dropped because ``target_5d = shift(-5)`` is NaN there. For live inference
    pass ``include_target=False`` — we need the latest row and we won't train
    anything on it anyway.
    """
    frame = _prepare_frame(df)
    features = pd.DataFrame(index=frame.index)

    returns_1d = frame["close"].pct_change()
    features["return_1d"] = returns_1d
    features["return_5d"] = frame["close"].pct_change(5)
    features["return_20d"] = frame["close"].pct_change(20)
    features["volatility_20d"] = returns_1d.rolling(window=20, min_periods=20).std()
    features["volume_ratio"] = frame["volume"] / frame["volume"].rolling(window=20, min_periods=20).mean()
    features["high_low_range"] = (frame["high"] - frame["low"]) / frame["close"].replace(0, np.nan)

    features["rsi_14"] = compute_rsi(frame["close"])

    macd = compute_macd(frame["close"])
    for column in macd.columns:
        features[column] = macd[column]

    bollinger = compute_bollinger_bands(frame["close"])
    for column in bollinger.columns:
        features[column] = bollinger[column]

    atr = compute_atr(frame)
    features["atr_14"] = atr
    features["atr_14_pct"] = atr / frame["close"].replace(0, np.nan)

    obv = compute_obv(frame)
    features["obv_slope"] = obv.pct_change(5) # with this, we can see the slope of the obv

    macro_features = _prepare_macro(macro, features.index)
    if macro_features is not None:
        for column in macro_features.columns:
            features[column] = macro_features[column]

    if include_target:
        features["target_5d"] = frame["close"].pct_change(5).shift(-5)
    return features.replace([np.inf, -np.inf], np.nan).dropna().copy() # dropna to remove the rows with NaN


def feature_columns_from_frame(feature_frame: pd.DataFrame) -> list[str]:
    return [column for column in feature_frame.columns if column != "target_5d"]


def align_feature_columns(
    frame: pd.DataFrame,
    columns: Iterable[str],
    *,
    strict: bool = False,
) -> pd.DataFrame:
    """Reorder ``frame`` to match ``columns`` exactly.

    With ``strict=True`` (live inference), raise if anything is missing —
    we'd rather fall back to a cached prediction than quietly feed the
    model zeroed-out features. With ``strict=False`` (notebooks, tests)
    missing columns are filled with 0.0 to keep older code running.
    """
    requested = list(columns)
    missing = [column for column in requested if column not in frame.columns]

    if missing:
        if strict:
            logger.error(
                "align_feature_columns strict-mode missing columns: %s",
                missing,
            )
            raise ValueError(
                f"missing required feature columns: {missing}. "
                "the caller was invoked with strict=True; refusing to "
                "silently fill with 0.0."
            )
        logger.debug(
            "align_feature_columns filling missing columns with 0.0: %s",
            missing,
        )

    ordered = frame.copy()
    for column in missing:
        ordered[column] = 0.0
    return ordered[requested]
