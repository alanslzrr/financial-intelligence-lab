"""
pydantic schemas for ai analysis

we define dtos for requesting and receiving analyses from openai
we validate that the analysis type matches the provided data
(portfolio_id for portfolio, asset_symbol for asset, mutually exclusive)
"""
from typing import Optional
from datetime import datetime
from uuid import UUID
from decimal import Decimal
from pydantic import BaseModel, Field, model_validator
from app.models.analysis import AnalysisType, AnalysisStatus


class TechnicalIndicators(BaseModel):
    """
    technical indicators calculated for an asset or portfolio

    this is flexible since not all indicators are required
    """
    rsi: Optional[Decimal] = None  # relative strength index (0-100)
    sma_20: Optional[Decimal] = None  # simple moving average 20 periods
    sma_50: Optional[Decimal] = None  # simple moving average 50 periods
    volatility: Optional[Decimal] = None  # volatility (standard deviation)
    trend: Optional[str] = None  # trend: BULLISH, BEARISH, NEUTRAL

    @model_validator(mode='before')
    @classmethod
    def read_moving_averages(cls, data):
        # the calculator stores {"moving_averages": {period: value}}; the period
        # is an int in memory and a string once it is read back from the database
        averages = data.get('moving_averages') if isinstance(data, dict) else None
        if not averages:
            return data
        by_period = {str(period): value for period, value in averages.items()}
        return {'sma_20': by_period.get('20'), 'sma_50': by_period.get('50'), **data}

    model_config = {"json_schema_extra": {
        "example": {
            "rsi": "65.5",
            "sma_20": "150.25",
            "sma_50": "148.75",
            "volatility": "2.5",
            "trend": "BULLISH"
        }
    }}


class AnalysisRequest(BaseModel):
    """
    request to ask for an analysis

    we validate that portfolio_id and asset_symbol are mutually exclusive
    """
    analysis_type: AnalysisType
    portfolio_id: Optional[UUID] = None
    asset_symbol: Optional[str] = None

    @model_validator(mode='after')
    def validate_request(self):
        # we validate that portfolio_id and asset_symbol are mutually exclusive
        # and match the requested analysis type

        if self.analysis_type == AnalysisType.PORTFOLIO:
            if not self.portfolio_id:
                raise ValueError('para analisis de portfolio, debe proporcionar portfolio_id')
            if self.asset_symbol:
                raise ValueError('para analisis de portfolio, no debe proporcionar asset_symbol')

        if self.analysis_type == AnalysisType.ASSET:
            if not self.asset_symbol:
                raise ValueError('para analisis de activo, debe proporcionar asset_symbol')
            if self.portfolio_id:
                raise ValueError('para analisis de activo, no debe proporcionar portfolio_id')

        return self

    model_config = {"json_schema_extra": {
        "examples": [
            {
                "analysis_type": "PORTFOLIO",
                "portfolio_id": "123e4567-e89b-12d3-a456-426614174000"
            },
            {
                "analysis_type": "ASSET",
                "asset_symbol": "AAPL"
            }
        ]
    }}


class AnalysisResponse(BaseModel):
    """
    response with the ai-generated analysis

    we always include a legal disclaimer for protection
    """
    id: UUID
    analysis_type: AnalysisType
    portfolio_id: Optional[UUID]
    asset_symbol: Optional[str]
    analysis_text: str
    technical_indicators: TechnicalIndicators
    generated_at: datetime
    expires_at: datetime
    disclaimer: str  # legal disclaimer always included

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "analysis_type": "ASSET",
                "portfolio_id": None,
                "asset_symbol": "AAPL",
                "analysis_text": "Analisis detallado del activo AAPL...",
                "technical_indicators": {
                    "rsi": "65.5",
                    "sma_20": "150.25",
                    "volatility": "2.5",
                    "trend": "BULLISH"
                },
                "generated_at": "2024-01-01T12:00:00Z",
                "expires_at": "2024-01-02T12:00:00Z",
                "disclaimer": "Este analisis es generado por IA..."
            }
        }
    }


class AnalysisRequestStatus(BaseModel):
    """
    response with the status of an async analysis request

    we use this to track whether the analysis is pending, completed or failed
    """
    id: UUID
    status: AnalysisStatus
    requested_at: datetime
    completed_at: Optional[datetime]
    error_message: Optional[str]
    analysis_id: Optional[UUID] = None  # id of the generated analysis (if completed)

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "status": "COMPLETED",
                "requested_at": "2024-01-01T12:00:00Z",
                "completed_at": "2024-01-01T12:05:00Z",
                "error_message": None,
                "analysis_id": "987e6543-e21b-43d3-a456-426614174000"
            }
        }
    }
