"""
price predictor runtime for notebook 02.

the notebook predicts one 5-day forward return per sample. in the api we map
that return into a simple forecast path so the frontend can keep its existing
`predicted_price` contract.

IMPORTANT: the LSTM produces exactly one number — the predicted 5-day forward
return. we only generate forecasts up to 5 business days. requests for longer
horizons are clamped to 5 days for the LSTM model.
"""
from __future__ import annotations

import json
import logging
import math
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

from app.core.paths import DATASETS_ROOT, ML_MODELS_ROOT
from app.ml.feature_builder import align_feature_columns, build_features, feature_columns_from_frame


logger = logging.getLogger(__name__)

# maximum forecast horizon the LSTM actually supports (5-day return)
LSTM_MAX_HORIZON = 5


@dataclass
class PredictionResult:
    predicted_return_5d: float
    rmse: float
    mae: float | None
    source: str


@dataclass
class _TickerArtifacts:
    model: "LSTMPredictor"
    scaler: object  # sklearn StandardScaler; opaque here
    feature_columns: list[str]


class LSTMPredictor(nn.Module):
    def __init__(
        self,
        input_size: int,
        hidden_size: int = 64,
        num_layers: int = 2,
        dropout: float = 0.3,
    ) -> None:
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            dropout=dropout if num_layers > 1 else 0.0,
            batch_first=True,
        )
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden_size, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        output, _ = self.lstm(x)
        last_hidden = output[:, -1, :]
        return self.fc(self.dropout(last_hidden)).squeeze(-1)


class PricePredictor:
    def __init__(self) -> None:
        self.model_type = os.getenv("PREDICTION_MODEL_TYPE", "lstm")
        self.horizon = int(os.getenv("PREDICTION_HORIZON_DAYS", "5"))
        self.lookback = int(os.getenv("PREDICTION_LOOKBACK_DAYS", "60"))
        self.device = torch.device("cpu")

        # key missing → we haven't tried to load it yet.
        # key present, value None → we tried and there's nothing on disk; use the fallback.
        self._ticker_cache: dict[str, _TickerArtifacts | None] = {}

        self._artifact_predictions: pd.DataFrame | None = None
        self._validation_metrics: dict | None = None
        self._macro_frame: pd.DataFrame | None = None
        self._macro_loaded = False

    @property
    def model_root(self) -> Path:
        return ML_MODELS_ROOT / "lstm"

    def _model_dir_for(self, symbol: str) -> Path:
        return self.model_root / symbol.upper()

    @property
    def macro_path(self) -> Path:
        return DATASETS_ROOT / "macro" / "macro_data.csv"

    @property
    def artifact_path(self) -> Path:
        return DATASETS_ROOT / "predictions" / "predictions_lstm.parquet"

    @property
    def metrics_path(self) -> Path:
        return DATASETS_ROOT / "predictions" / "validation_metrics.json"

    def _load_macro_frame(self) -> pd.DataFrame | None:
        """load ``macro_data.csv`` once and cache it for every prediction."""
        if self._macro_loaded:
            return self._macro_frame

        self._macro_loaded = True
        if not self.macro_path.exists():
            logger.warning(
                "macro file not found at %s; live predictions will fall back "
                "to the cached artifact parquet instead of running the lstm",
                self.macro_path,
            )
            return None

        try:
            frame = pd.read_csv(self.macro_path)
            self._macro_frame = frame
            logger.info("loaded macro frame from %s (%d rows)", self.macro_path, len(frame))
        except Exception as exc:
            logger.warning("failed to load macro frame from %s: %s", self.macro_path, exc)
            self._macro_frame = None
        return self._macro_frame

    def _load_ticker_artifacts(self, symbol: str) -> _TickerArtifacts | None:
        """lazy-load ``ml_models/lstm/{SYMBOL}/`` and cache in memory."""
        symbol = symbol.upper()
        if symbol in self._ticker_cache:
            return self._ticker_cache[symbol]

        ticker_dir = self._model_dir_for(symbol)
        model_path = ticker_dir / "model.pt"
        scaler_path = ticker_dir / "scaler.pkl"
        features_path = ticker_dir / "feature_columns.json"

        if not model_path.exists() or not scaler_path.exists() or not features_path.exists():
            logger.info(
                "no per-ticker artifacts for %s under %s; using cached notebook outputs",
                symbol,
                ticker_dir,
            )
            self._ticker_cache[symbol] = None
            return None

        try:
            import joblib

            state = torch.load(model_path, map_location=self.device, weights_only=True)
            input_size = int(state["lstm.weight_ih_l0"].shape[1])
            model = LSTMPredictor(input_size=input_size)
            model.load_state_dict(state)
            model.eval()
            scaler = joblib.load(scaler_path)
            feature_columns = json.loads(features_path.read_text())

            artifacts = _TickerArtifacts(
                model=model,
                scaler=scaler,
                feature_columns=list(feature_columns),
            )
            self._ticker_cache[symbol] = artifacts
            logger.info(
                "loaded per-ticker lstm for %s from %s (input_size=%d, cols=%d)",
                symbol,
                model_path,
                input_size,
                len(feature_columns),
            )
            return artifacts
        except Exception as exc:
            logger.warning("failed to load per-ticker lstm for %s: %s", symbol, exc)
            self._ticker_cache[symbol] = None
            return None

    def _load_artifacts(self) -> None:
        if self._artifact_predictions is None and self.artifact_path.exists():
            self._artifact_predictions = pd.read_parquet(self.artifact_path)
            self._artifact_predictions["ticker"] = self._artifact_predictions["ticker"].astype(str).str.upper()
            self._artifact_predictions["date"] = pd.to_datetime(self._artifact_predictions["date"])

        if self._validation_metrics is None and self.metrics_path.exists():
            self._validation_metrics = json.loads(self.metrics_path.read_text())

    def _metrics_for_symbol(self, symbol: str) -> tuple[float, float | None]:
        """return (rmse, mae) for a symbol from validation metrics."""
        self._load_artifacts()
        if not self._validation_metrics:
            return 0.080856, 0.055713

        lstm_metrics = self._validation_metrics.get("lstm", {})
        per_ticker = lstm_metrics.get("per_ticker", {})
        symbol_metrics = per_ticker.get(symbol.upper(), {})
        aggregate = lstm_metrics.get("aggregate", {})

        rmse = float(symbol_metrics.get("rmse") or aggregate.get("rmse") or 0.080856)
        mae_val = symbol_metrics.get("mae") or aggregate.get("mae")
        mae = float(mae_val) if mae_val is not None else None

        return rmse, mae

    def _artifact_prediction(self, symbol: str, ohlcv_data: pd.DataFrame) -> PredictionResult:
        self._load_artifacts()
        symbol = symbol.upper()
        rmse, mae = self._metrics_for_symbol(symbol)

        if self._artifact_predictions is not None:
            rows = self._artifact_predictions[self._artifact_predictions["ticker"] == symbol]
            if not rows.empty:
                latest = rows.sort_values("date").iloc[-1]
                logger.info("prediction source=artifact_prediction_table ticker=%s", symbol)
                return PredictionResult(
                    predicted_return_5d=float(latest["predicted_return_5d"]),
                    rmse=rmse,
                    mae=mae,
                    source="artifact_prediction_table",
                )

        if len(ohlcv_data) >= 6:
            close = self._prepare_ohlcv(ohlcv_data)["close"]
            naive = float(close.pct_change(5).iloc[-1])
        else:
            naive = 0.0

        logger.info("prediction source=naive_5d_return_fallback ticker=%s", symbol)
        return PredictionResult(
            predicted_return_5d=naive,
            rmse=rmse,
            mae=mae,
            source="naive_5d_return_fallback",
        )

    def _prepare_ohlcv(self, ohlcv_data: pd.DataFrame) -> pd.DataFrame:
        frame = ohlcv_data.copy()
        frame.columns = [str(column).lower() for column in frame.columns]

        if "date" in frame.columns:
            frame["date"] = pd.to_datetime(frame["date"], utc=False)
            frame = frame.sort_values("date").set_index("date")
        else:
            frame.index = pd.to_datetime(frame.index, utc=False)
            frame = frame.sort_index()

        return frame

    def predict_return(self, symbol: str, ohlcv_data: pd.DataFrame) -> PredictionResult:
        symbol = symbol.upper()
        frame = self._prepare_ohlcv(ohlcv_data)

        artifacts = self._load_ticker_artifacts(symbol)
        if artifacts is None:
            return self._artifact_prediction(symbol, frame)

        try:
            macro_frame = self._load_macro_frame()
            # include_target=False so the last HORIZON rows (which have no
            # label yet) stay in the frame — inference needs the most recent
            # row, training doesn't.
            feature_frame = build_features(frame, macro=macro_frame, include_target=False)
            if len(feature_frame) < self.lookback:
                return self._artifact_prediction(symbol, frame)

            # strict=True — if any column the model was trained on isn't
            # here right now, drop to the parquet fallback instead of
            # feeding the model a zeroed-out feature.
            feature_input = align_feature_columns(
                feature_frame,
                artifacts.feature_columns,
                strict=True,
            )
            sequence = feature_input.tail(self.lookback).to_numpy(dtype=np.float32)
            sequence = artifacts.scaler.transform(sequence)

            with torch.no_grad():
                tensor = torch.tensor(sequence, dtype=torch.float32, device=self.device).unsqueeze(0)
                predicted_return = float(artifacts.model(tensor).cpu().item())

            rmse, mae = self._metrics_for_symbol(symbol)
            logger.info("prediction source=persisted_lstm_model ticker=%s", symbol)
            return PredictionResult(
                predicted_return_5d=predicted_return,
                rmse=rmse,
                mae=mae,
                source="persisted_lstm_model",
            )
        except ValueError as exc:
            # strict-mode missing columns → log loud and fall back
            logger.warning(
                "lstm inference aborted for %s due to missing features: %s",
                symbol,
                exc,
            )
            return self._artifact_prediction(symbol, frame)
        except Exception as exc:
            logger.warning("lstm inference failed for %s: %s", symbol, exc)
            return self._artifact_prediction(symbol, frame)

    def predict(self, symbol: str, ohlcv_data: pd.DataFrame) -> list[dict]:
        frame = self._prepare_ohlcv(ohlcv_data)
        result = self.predict_return(symbol, frame)

        # clamp horizon to what the LSTM actually supports
        horizon_days = min(self.horizon, LSTM_MAX_HORIZON)

        if frame.empty:
            return []

        last_close = float(frame["close"].iloc[-1])
        last_date = pd.Timestamp(frame.index[-1])
        forecast_dates = pd.bdate_range(start=last_date + pd.Timedelta(days=1), periods=horizon_days)

        forecasts: list[dict] = []
        for step, forecast_date in enumerate(forecast_dates, start=1):
            # geometric interpolation of the 5-day return (compound returns)
            step_return = (1 + result.predicted_return_5d) ** (step / LSTM_MAX_HORIZON) - 1
            predicted_price = last_close * (1 + step_return)

            # confidence band: grows with sqrt(t) to reflect increasing uncertainty
            interval_t = 1.96 * result.rmse * math.sqrt(step / LSTM_MAX_HORIZON)
            forecasts.append(
                {
                    "date": forecast_date.date(),
                    "predicted_price": round(predicted_price, 4),
                    "confidence_lower": round(predicted_price * (1 - interval_t), 4),
                    "confidence_upper": round(predicted_price * (1 + interval_t), 4),
                }
            )

        return forecasts
