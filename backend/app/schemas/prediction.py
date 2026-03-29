from pydantic import BaseModel, Field
from datetime import date, datetime
from uuid import UUID


class PredictionRequest(BaseModel):
    asset_id: UUID
    model_name: str = "lstm-v1"
    horizon_days: int = Field(default=5, ge=1, le=30)
    lookback_days: int = Field(default=60, ge=20, le=252)


class PriceForecast(BaseModel):
    date: date
    predicted_price: float
    confidence_lower: float | None = None
    confidence_upper: float | None = None


class PredictionResponse(BaseModel):
    symbol: str
    model_type: str
    horizon_days: int
    forecasts: list[PriceForecast]
    mae: float | None = None
    rmse: float | None = None


class PredictionOut(BaseModel):
    id: UUID
    asset_id: UUID
    model_name: str
    horizon_days: int
    predicted_price: float
    predicted_direction: str | None
    confidence: float | None
    predicted_at: datetime

    class Config:
        from_attributes = True


class PredictionTaskResponse(BaseModel):
    task_id: str
    status: str
    message: str
