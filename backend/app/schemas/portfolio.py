"""
pydantic schemas for portfolios and positions

we define the dtos for portfolio crud operations
pydantic validates the data automatically and generates openapi docs

includes:
- PortfolioCreate: create a new portfolio
- PortfolioUpdate: update a portfolio (patch semantics)
- PortfolioAssetResponse: response for an individual position
- PortfolioResponse: basic portfolio response without positions
- PortfolioDetailResponse: full response with all positions
"""
from typing import Optional, List
from datetime import datetime
from uuid import UUID
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator


class PortfolioCreate(BaseModel):
    """
    request to create a new portfolio

    we validate that the name is not empty and the currency follows iso 4217
    """
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    base_currency: str = Field(default="USD", max_length=3)

    @field_validator('base_currency')
    @classmethod
    def validate_currency(cls, v: str) -> str:
        # force uppercase, 3 letters
        v = v.upper()
        if len(v) != 3 or not v.isalpha():
            raise ValueError('moneda debe ser codigo iso 4217 de 3 letras')
        return v

    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        # min_length runs before trimming, so blank names are rejected here
        v = v.strip()
        if not v:
            raise ValueError('el nombre no puede estar vacio')
        return v

    model_config = {"json_schema_extra": {
        "example": {
            "name": "Mi Portfolio Conservador",
            "description": "Inversiones a largo plazo con bajo riesgo",
            "base_currency": "USD"
        }
    }}


class PortfolioUpdate(BaseModel):
    """
    request to update a portfolio

    all fields are optional (patch semantics - we only update what is sent)
    """
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    base_currency: Optional[str] = Field(None, max_length=3)

    @field_validator('base_currency')
    @classmethod
    def validate_currency(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.upper()
        if len(v) != 3 or not v.isalpha():
            raise ValueError('moneda debe ser codigo iso 4217 de 3 letras')
        return v

    @field_validator('name')
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError('el nombre no puede estar vacio')
        return v

    model_config = {"json_schema_extra": {
        "example": {
            "name": "Portfolio Actualizado",
            "description": "Nueva descripcion"
        }
    }}


class PortfolioAssetResponse(BaseModel):
    """
    response for an asset position within the portfolio
    we include calculated metrics like gain/loss and current value
    """
    id: UUID
    asset_symbol: str
    quantity: Decimal
    average_price: Decimal
    current_price: Decimal
    position_value: Decimal  # qty * current_price
    gain_loss: Decimal  # absolute gain/loss
    gain_loss_percent: Decimal  # percentage gain/loss
    updated_at: datetime

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "asset_symbol": "AAPL",
                "quantity": "10.00000000",
                "average_price": "150.50",
                "current_price": "160.25",
                "position_value": "1602.50",
                "gain_loss": "97.50",
                "gain_loss_percent": "6.48",
                "updated_at": "2024-01-01T12:00:00Z"
            }
        }
    }


class PortfolioResponse(BaseModel):
    """
    basic portfolio response without individual positions
    we include aggregated metrics for the whole portfolio
    """
    id: UUID
    user_id: UUID
    name: str
    description: Optional[str]
    base_currency: str
    total_value: Decimal
    total_cost: Decimal
    total_gain_loss: Decimal
    total_gain_loss_percent: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "user_id": "987e6543-e21b-43d3-a456-426614174000",
                "name": "Mi Portfolio",
                "description": "Portfolio principal",
                "base_currency": "USD",
                "total_value": "50000.00",
                "total_cost": "45000.00",
                "total_gain_loss": "5000.00",
                "total_gain_loss_percent": "11.11",
                "created_at": "2024-01-01T12:00:00Z",
                "updated_at": "2024-01-01T12:00:00Z"
            }
        }
    }


class PortfolioDetailResponse(BaseModel):
    """
    full portfolio response with all positions included
    we use this to show the entire portfolio in a single api call
    """
    id: UUID
    user_id: UUID
    name: str
    description: Optional[str]
    base_currency: str
    total_value: Decimal
    total_cost: Decimal
    total_gain_loss: Decimal
    total_gain_loss_percent: Decimal
    created_at: datetime
    updated_at: datetime

    # list of positions in the portfolio
    assets: List[PortfolioAssetResponse] = Field(default_factory=list)

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "user_id": "987e6543-e21b-43d3-a456-426614174000",
                "name": "Mi Portfolio",
                "description": "Portfolio principal",
                "base_currency": "USD",
                "total_value": "50000.00",
                "total_cost": "45000.00",
                "total_gain_loss": "5000.00",
                "total_gain_loss_percent": "11.11",
                "created_at": "2024-01-01T12:00:00Z",
                "updated_at": "2024-01-01T12:00:00Z",
                "assets": [
                    {
                        "id": "111e4567-e89b-12d3-a456-426614174000",
                        "asset_symbol": "AAPL",
                        "quantity": "10.00000000",
                        "average_price": "150.50",
                        "current_price": "160.25",
                        "position_value": "1602.50",
                        "gain_loss": "97.50",
                        "gain_loss_percent": "6.48",
                        "updated_at": "2024-01-01T12:00:00Z"
                    }
                ]
            }
        }
    }
