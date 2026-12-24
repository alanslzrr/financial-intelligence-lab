"""Fallback order of the price predictor: saved model, notebook table, naive return."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import app.ml.price_predictor as price_predictor
from app.ml.price_predictor import PricePredictor
from app.services.data_loader import load_cached_price_frame
from tests.helpers import make_ohlcv


@pytest.fixture
def predictor(tmp_path, monkeypatch) -> PricePredictor:
    """Predictor with no artifacts on disk."""
    monkeypatch.setattr(price_predictor, "ML_MODELS_ROOT", tmp_path / "models")
    monkeypatch.setattr(price_predictor, "DATASETS_ROOT", tmp_path / "datasets")
    return PricePredictor()


def notebook_table(**rows: float) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticker": list(rows) * 2,
            "date": pd.to_datetime(["2023-12-28"] * len(rows) + ["2023-12-29"] * len(rows)),
            "predicted_return_5d": [0.99] * len(rows) + list(rows.values()),
        }
    )


def test_saved_model_is_used_when_its_artifacts_exist():
    prices = load_cached_price_frame("AAPL").tail(400)

    first = PricePredictor().predict_return("aapl", prices)
    second = PricePredictor().predict_return("AAPL", prices)

    assert first.source == "persisted_lstm_model"
    assert abs(first.predicted_return_5d) < 0.5
    # dropout must be off at inference time
    assert first == second


def test_unknown_ticker_uses_the_latest_row_of_the_notebook_table(predictor, ohlcv):
    predictor._artifact_predictions = notebook_table(ZZZ=0.031)

    result = predictor.predict_return("zzz", ohlcv)

    assert result.source == "artifact_prediction_table"
    assert result.predicted_return_5d == pytest.approx(0.031)


def test_naive_return_is_the_last_resort(predictor, ohlcv):
    result = predictor.predict_return("ZZZ", ohlcv)

    assert result.source == "naive_5d_return_fallback"
    assert result.predicted_return_5d == pytest.approx(ohlcv["close"].iloc[-1] / ohlcv["close"].iloc[-6] - 1)
    assert predictor.predict_return("ZZZ", ohlcv.tail(5)).predicted_return_5d == 0.0


def test_missing_macro_data_falls_back_instead_of_feeding_zeros():
    predictor = PricePredictor()
    predictor._macro_loaded = True  # tried to load it and found nothing
    predictor._artifact_predictions = notebook_table(AAPL=0.012)

    result = predictor.predict_return("AAPL", load_cached_price_frame("AAPL").tail(400))

    assert predictor._load_ticker_artifacts("AAPL") is not None
    assert result.source == "artifact_prediction_table"
    assert result.predicted_return_5d == pytest.approx(0.012)


def test_history_shorter_than_the_lookback_falls_back():
    predictor = PricePredictor()
    predictor._artifact_predictions = notebook_table(AAPL=0.012)

    # 60 rows are enough for the lookback but not after the indicators warm up
    result = predictor.predict_return("AAPL", load_cached_price_frame("AAPL").tail(60))

    assert result.source == "artifact_prediction_table"


def test_corrupt_model_files_fall_back_and_are_not_retried(predictor, ohlcv):
    model_dir = predictor._model_dir_for("ZZZ")
    model_dir.mkdir(parents=True)
    for name in ("model.pt", "scaler.pkl", "feature_columns.json"):
        (model_dir / name).write_bytes(b"not a model")

    assert predictor.predict_return("ZZZ", ohlcv).source == "naive_5d_return_fallback"
    assert predictor._ticker_cache == {"ZZZ": None}


def test_error_metrics_prefer_the_ticker_over_the_aggregate(predictor):
    predictor._validation_metrics = {
        "lstm": {"per_ticker": {"AAPL": {"rmse": 0.05, "mae": 0.04}}, "aggregate": {"rmse": 0.08, "mae": 0.06}}
    }

    assert predictor._metrics_for_symbol("aapl") == (0.05, 0.04)
    assert predictor._metrics_for_symbol("ZZZ") == (0.08, 0.06)


def test_forecast_path_compounds_to_the_predicted_return(predictor):
    prices = make_ohlcv(days=100, end="2024-06-07")  # a Friday
    predictor._artifact_predictions = notebook_table(ZZZ=0.05)
    predictor._validation_metrics = {"lstm": {"aggregate": {"rmse": 0.04, "mae": 0.03}}}

    forecast = predictor.predict("ZZZ", prices)

    dates = [row["date"].isoformat() for row in forecast]
    assert dates == ["2024-06-10", "2024-06-11", "2024-06-12", "2024-06-13", "2024-06-14"]
    path = [row["predicted_price"] for row in forecast]
    assert path[-1] == pytest.approx(prices["close"].iloc[-1] * 1.05, abs=1e-3)
    growth = np.diff(np.log([prices["close"].iloc[-1], *path]))
    np.testing.assert_allclose(growth, growth[0], atol=1e-5)
    widths = [(row["confidence_upper"] - row["confidence_lower"]) / row["predicted_price"] for row in forecast]
    assert widths == sorted(widths)
    assert widths[-1] == pytest.approx(2 * 1.96 * 0.04, abs=1e-4)


def test_horizon_is_clamped_to_the_five_days_the_model_supports(predictor, ohlcv):
    predictor.horizon = 20
    assert len(predictor.predict("ZZZ", ohlcv)) == 5
    predictor.horizon = 2
    assert len(predictor.predict("ZZZ", ohlcv)) == 2


def test_empty_history_gives_no_forecast(predictor):
    empty = pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

    assert predictor.predict("ZZZ", empty) == []
