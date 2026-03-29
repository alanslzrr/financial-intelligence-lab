"""
pydantic schemas for market data

we define dtos for asset info and prices
we use the ohlcv structure (open high low close volume) for historical data
"""
from typing import List
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field
from app.models.asset import AssetType


class AssetInfo(BaseModel):
    """basic info about an asset like symbol, name, type"""
    symbol: str
    name: str
    asset_type: AssetType
    currency: str
    exchange: str | None
    description: str | None

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "symbol": "AAPL",
                "name": "Apple Inc.",
                "asset_type": "STOCK",
                "currency": "USD",
                "exchange": "NASDAQ",
                "description": "Tecnologia - Electronica de consumo"
            }
        }
    }


class PricePoint(BaseModel):
    """
    a single ohlcv price point (open high low close volume)

    this is the standard structure for historical prices, compatible with market apis
    """
    timestamp: datetime
    open_price: Decimal
    high_price: Decimal
    low_price: Decimal
    close_price: Decimal
    volume: Decimal

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "timestamp": "2024-01-01T00:00:00Z",
                "open_price": "150.00",
                "high_price": "152.50",
                "low_price": "149.00",
                "close_price": "151.25",
                "volume": "1000000"
            }
        }
    }


class CurrentPriceResponse(BaseModel):
    """response with the current price of an asset"""
    symbol: str
    price: Decimal
    timestamp: datetime
    currency: str = Field(default="USD")

    model_config = {"json_schema_extra": {
        "example": {
            "symbol": "AAPL",
            "price": "175.50",
            "timestamp": "2024-01-01T15:30:00Z",
            "currency": "USD"
        }
    }}


class HistoricalPriceResponse(BaseModel):
    """response with a list of historical prices (time series)"""
    symbol: str
    currency: str
    prices: List[PricePoint]

    model_config = {"json_schema_extra": {
        "example": {
            "symbol": "AAPL",
            "currency": "USD",
            "prices": [
                {
                    "timestamp": "2024-01-01T00:00:00Z",
                    "open_price": "150.00",
                    "high_price": "152.50",
                    "low_price": "149.00",
                    "close_price": "151.25",
                    "volume": "1000000"
                }
            ]
        }
    }}


class AssetSearchResult(BaseModel):
    """result from a fuzzy search by symbol or name"""
    symbol: str
    name: str
    asset_type: AssetType
    currency: str

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "symbol": "AAPL",
                "name": "Apple Inc.",
                "asset_type": "STOCK",
                "currency": "USD"
            }
        }
    }
