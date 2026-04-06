"""volatility prediction service for the notebook 04 runtime path."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.schemas.volatility import VolatilityPredictionRequest, VolatilityPredictionResponse
from app.services.data_loader import load_ohlcv_frame
from app.services.market_service import MarketDataService
from app.vision.volatility_forecaster import VolatilityForecaster


class VolatilityService:
    def __init__(self, db: Session):
        self.db = db
        self.market_service = MarketDataService(db)
        self.forecaster = VolatilityForecaster()

    def predict_symbol(self, symbol: str, request: VolatilityPredictionRequest) -> VolatilityPredictionResponse:
        symbol = symbol.upper()
        ohlcv_frame = load_ohlcv_frame(
            symbol=symbol,
            market_service=self.market_service,
            days=max(request.lookback_days + 30, 120),
        )
        if ohlcv_frame.empty or len(ohlcv_frame) < request.lookback_days:
            raise ValueError(f"insufficient ohlcv data for {symbol}")

        result = self.forecaster.predict(symbol, ohlcv_frame.tail(request.lookback_days + 30))
        return VolatilityPredictionResponse(
            symbol=symbol,
            predicted_vol_5d=result["predicted_vol_5d"],
            model_used=result["model_used"],
            har_rv_prediction=result["har_rv_prediction"],
            as_of_date=ohlcv_frame.index[-1].date(),
        )
