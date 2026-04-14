"""price prediction service."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.ml.price_predictor import PricePredictor
from app.models.asset import AssetType
from app.models.prediction import Prediction
from app.repositories.asset import AssetRepository
from app.schemas.prediction import (
    PredictionRequest,
    PredictionResponse,
    PredictionReturnResponse,
    PriceForecast,
)
from app.services.data_loader import load_ohlcv_frame
from app.services.market_service import MarketDataService


class PredictionService:
    def __init__(self, db: Session):
        self.db = db
        self.asset_repo = AssetRepository(db)
        self.market_service = MarketDataService(db)
        self.predictor = PricePredictor()

    def _ensure_asset(self, symbol: str):
        asset = self.asset_repo.get_by_symbol(symbol.upper())
        if asset is None:
            asset = self.asset_repo.get_or_create(
                symbol=symbol.upper(),
                name=symbol.upper(),
                asset_type=AssetType.STOCK,
                currency="USD",
            )
        return asset

    def predict_symbol_return(self, symbol: str, request: PredictionRequest) -> PredictionReturnResponse:
        symbol = symbol.upper()
        self.predictor.horizon = request.horizon_days
        self.predictor.lookback = request.lookback_days

        ohlcv_frame = load_ohlcv_frame(
            symbol=symbol,
            market_service=self.market_service,
            days=max(request.lookback_days + 252, 400),
        )
        if ohlcv_frame.empty or len(ohlcv_frame) < request.lookback_days:
            raise ValueError(f"insufficient ohlcv data for {symbol}")

        raw_prediction = self.predictor.predict_return(symbol, ohlcv_frame)
        interval = 1.96 * raw_prediction.rmse

        return PredictionReturnResponse(
            symbol=symbol,
            model_type=request.model_type,
            horizon_days=request.horizon_days,
            predicted_return_5d=raw_prediction.predicted_return_5d,
            confidence_lower=raw_prediction.predicted_return_5d - interval,
            confidence_upper=raw_prediction.predicted_return_5d + interval,
            rmse=raw_prediction.rmse,
            mae=raw_prediction.mae,
            source=raw_prediction.source,
        )

    def predict_symbol(self, symbol: str, request: PredictionRequest) -> PredictionResponse:
        symbol = symbol.upper()
        raw_prediction_response = self.predict_symbol_return(symbol, request)
        ohlcv_frame = load_ohlcv_frame(
            symbol=symbol,
            market_service=self.market_service,
            days=max(request.lookback_days + 252, 400),
        )
        forecast_rows = self.predictor.predict(symbol, ohlcv_frame)
        forecasts = [PriceForecast(**row) for row in forecast_rows]

        asset = self._ensure_asset(symbol)
        final_forecast = forecasts[-1]
        direction = "UP" if raw_prediction_response.predicted_return_5d >= 0 else "DOWN"
        confidence = max(0.0, min(1.0, 1.0 - (raw_prediction_response.rmse or 0.0) / 0.25))

        record = Prediction(
            asset_id=asset.id,
            model_name=request.model_name or f"{request.model_type}-v1",
            horizon_days=request.horizon_days,
            predicted_price=final_forecast.predicted_price,
            predicted_direction=direction,
            confidence=confidence,
            features_used={
                "predicted_return_5d": raw_prediction_response.predicted_return_5d,
                "rmse": raw_prediction_response.rmse,
                "source": raw_prediction_response.source,
            },
        )
        self.db.add(record)
        self.db.commit()

        # the actual horizon may be clamped by the model (LSTM → 5 days max)
        actual_horizon = len(forecasts)

        # extract last close from OHLCV for the current_price field
        prepared = ohlcv_frame.copy()
        prepared.columns = [str(c).lower() for c in prepared.columns]
        if "date" in prepared.columns:
            prepared = prepared.sort_values("date")
        current_price = float(prepared["close"].iloc[-1]) if not prepared.empty else None

        return PredictionResponse(
            symbol=symbol,
            model_type=request.model_type,
            horizon_days=actual_horizon,
            current_price=current_price,
            forecasts=forecasts,
            mae=raw_prediction_response.mae,
            rmse=raw_prediction_response.rmse,
            source=raw_prediction_response.source,
        )
