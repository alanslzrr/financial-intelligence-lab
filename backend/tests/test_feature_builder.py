"""Feature construction for the return model."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from app.core.paths import ML_MODELS_ROOT
from app.ml.feature_builder import (
    MACRO_COLUMNS,
    align_feature_columns,
    build_features,
    compute_rsi,
    feature_columns_from_frame,
)


@pytest.fixture
def macro(ohlcv) -> pd.DataFrame:
    values = {column: np.linspace(1.0, 2.0, len(ohlcv)) for column in MACRO_COLUMNS}
    return pd.DataFrame({"date": ohlcv.index, **values})


def test_columns_match_the_contract_of_the_saved_models(ohlcv, macro):
    saved = json.loads((ML_MODELS_ROOT / "lstm" / "AAPL" / "feature_columns.json").read_text())

    features = build_features(ohlcv, macro=macro)

    assert feature_columns_from_frame(features) == saved
    assert not features.isna().to_numpy().any()


def test_price_features_match_their_definition(ohlcv):
    features = build_features(ohlcv, include_target=False)
    day = features.index[-1]
    close = ohlcv["close"]
    daily = close.pct_change()

    assert day == ohlcv.index[-1]
    assert features.loc[day, "return_1d"] == pytest.approx(close.iloc[-1] / close.iloc[-2] - 1)
    assert features.loc[day, "return_5d"] == pytest.approx(close.iloc[-1] / close.iloc[-6] - 1)
    assert features.loc[day, "return_20d"] == pytest.approx(close.iloc[-1] / close.iloc[-21] - 1)
    assert features.loc[day, "volatility_20d"] == pytest.approx(daily.tail(20).std())
    assert features.loc[day, "volume_ratio"] == pytest.approx(
        ohlcv["volume"].iloc[-1] / ohlcv["volume"].tail(20).mean()
    )


def test_features_never_use_future_prices(ohlcv, macro):
    cut = 200
    full = build_features(ohlcv, macro=macro, include_target=False)
    past_only = build_features(ohlcv.head(cut), macro=macro, include_target=False)

    assert past_only.index[-1] == ohlcv.index[cut - 1]
    pd.testing.assert_frame_equal(past_only, full.loc[past_only.index])


def test_target_is_the_next_five_day_return(ohlcv):
    features = build_features(ohlcv, include_target=True)

    # the last five rows have no label yet
    assert features.index[-1] == ohlcv.index[-6]
    assert features["target_5d"].iloc[-1] == pytest.approx(ohlcv["close"].iloc[-1] / ohlcv["close"].iloc[-6] - 1)


def test_macro_values_are_carried_forward_and_never_backwards(ohlcv):
    start = ohlcv.index[100]
    macro = pd.DataFrame({"date": [start, ohlcv.index[150]], "DFF": [1.0, 2.0]})

    features = build_features(ohlcv, macro=macro, include_target=False)

    assert features.index[0] == start
    assert features.loc[ohlcv.index[149], "macro_DFF"] == 1.0
    assert features.loc[ohlcv.index[150], "macro_DFF"] == 2.0
    assert features["macro_DFF"].iloc[-1] == 2.0


def test_input_order_and_column_case_do_not_matter(ohlcv):
    shuffled = ohlcv.sample(frac=1.0, random_state=1).reset_index()
    shuffled.columns = [column.upper() for column in shuffled.columns]

    pd.testing.assert_frame_equal(build_features(shuffled), build_features(ohlcv), check_names=False, check_freq=False)


def test_missing_price_columns_are_rejected(ohlcv):
    with pytest.raises(ValueError, match="volume"):
        build_features(ohlcv.drop(columns="volume"))


def test_rows_with_undefined_ratios_are_dropped(ohlcv):
    ohlcv = ohlcv.copy()
    ohlcv.iloc[-3, ohlcv.columns.get_loc("close")] = 0.0

    features = build_features(ohlcv, include_target=False)

    assert np.isfinite(features.to_numpy()).all()
    assert ohlcv.index[-3] not in features.index


def test_rsi_stays_in_range_and_follows_the_trend(ohlcv):
    rsi = compute_rsi(ohlcv["close"]).dropna()
    falling = compute_rsi(pd.Series(np.linspace(100, 50, 60)))

    assert rsi.between(0, 100).all()
    assert falling.iloc[-1] == pytest.approx(0.0)


def test_alignment_orders_columns_and_fills_or_rejects_missing_ones():
    frame = pd.DataFrame({"b": [1.0], "a": [2.0], "unused": [3.0]})

    relaxed = align_feature_columns(frame, ["a", "b", "c"])
    assert relaxed.columns.tolist() == ["a", "b", "c"]
    assert relaxed.iloc[0].tolist() == [2.0, 1.0, 0.0]

    with pytest.raises(ValueError, match="'c'"):
        align_feature_columns(frame, ["a", "b", "c"], strict=True)
