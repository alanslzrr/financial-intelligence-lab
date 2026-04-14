from typing import Literal

from pydantic import BaseModel, Field, model_validator
from datetime import date, datetime
from uuid import UUID


class PredictionRequest(BaseModel):
    asset_id: UUID | None = None
    model_type: Literal["lstm"] = "lstm"
    model_name: str | None = None
    horizon_days: int = Field(default=5, ge=1, le=5)
    lookback_days: int = Field(default=60, ge=20, le=252)

    @model_validator(mode="after")
    def sync_model_name(self):
        if not self.model_name:
            self.model_name = f"{self.model_type}-v1"
        return self

    model_config = {"protected_namespaces": ()}


class PriceForecast(BaseModel):
    date: date
    predicted_price: float
    confidence_lower: float | None = None
    confidence_upper: float | None = None


class PredictionResponse(BaseModel):
    symbol: str
    model_type: str
    horizon_days: int
    current_price: float | None = None
    forecasts: list[PriceForecast]
    mae: float | None = None
    rmse: float | None = None
    # which code path produced this forecast:
    #   "persisted_lstm_model"       -> loaded weights from ml_models/lstm
    #   "artifact_prediction_table"  -> served a notebook-exported parquet
    #   "naive_5d_return_fallback"   -> last-resort pct_change(5) estimate
    source: str | None = None

    model_config = {"protected_namespaces": ()}


class PredictionReturnResponse(BaseModel):
    symbol: str
    model_type: str
    horizon_days: int
    predicted_return_5d: float
    confidence_lower: float | None = None
    confidence_upper: float | None = None
    rmse: float | None = None
    mae: float | None = None
    source: str | None = None

    model_config = {"protected_namespaces": ()}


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
        protected_namespaces = ()


class PredictionTaskResponse(BaseModel):
    task_id: str
    status: str
    message: str
