from datetime import date

from pydantic import BaseModel, Field


class VolatilityPredictionRequest(BaseModel):
    lookback_days: int = Field(default=60, ge=20, le=252)
    horizon_days: int = Field(default=5, ge=1, le=30)


class VolatilityPredictionResponse(BaseModel):
    symbol: str
    predicted_vol_5d: float
    model_used: str
    har_rv_prediction: float
    as_of_date: date

    model_config = {"protected_namespaces": ()}
