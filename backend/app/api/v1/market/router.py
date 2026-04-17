"""
market data endpoints

we expose:
- GET /assets/search: search assets by symbol or name
- GET /assets/{symbol}: get asset info
- GET /prices/{symbol}/current: get current price
- GET /prices/{symbol}/historical: get historical prices

search and price endpoints are public. creating catalog assets requires an
active user because it mutates local state.
"""
from typing import List, Optional
from datetime import datetime
from decimal import Decimal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_current_active_user, get_db
from app.repositories.asset import AssetRepository
from app.services.market_service import MarketDataService
from app.schemas.market import (
    AssetInfo,
    AssetSearchResult,
    CurrentPriceResponse,
    HistoricalPriceResponse,
    PricePoint
)
from app.models.user import User
from app.models.asset import AssetType


router = APIRouter(prefix="/market", tags=["Mercado"])


# asset endpoints

@router.get("/assets/search", response_model=List[AssetSearchResult])
def search_assets(
    q: str = Query(..., min_length=1, max_length=50, description="Término de búsqueda"),
    limit: int = Query(20, ge=1, le=100, description="Máximo de resultados"),
    db: Session = Depends(get_db)
):
    """
    searches assets by symbol or name

    we look in the local catalog first, then query alpha vantage if nothing comes up

    params:
    - q: search term (min 1 char)
    - limit: max results to return (default 20, max 100)

    returns a list of matching assets
    """
    market_service = MarketDataService(db)
    results = market_service.search_assets(q)

    # cap results
    results = results[:limit]

    return [
        AssetSearchResult(
            symbol=result["symbol"],
            name=result["name"],
            asset_type=result["type"],
            currency=result.get("currency", "USD")
        )
        for result in results
    ]


@router.get("/assets/{symbol}", response_model=AssetInfo)
def get_asset_info(
    symbol: str,
    db: Session = Depends(get_db)
):
    """
    gets detailed info for an asset by its symbol

    returns symbol, name, asset type (STOCK, ETF, CRYPTO),
    currency, exchange and description
    """
    asset_repo = AssetRepository(db)
    asset = asset_repo.get_by_symbol(symbol.upper())

    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"activo '{symbol}' no encontrado en catalogo local. usa /search para buscar en alpha vantage"
        )

    return AssetInfo(
        symbol=asset.symbol,
        name=asset.name,
        asset_type=asset.asset_type,
        currency=asset.currency,
        exchange=asset.exchange,
        description=asset.description
    )


# price endpoints

@router.get("/prices/{symbol}/current", response_model=CurrentPriceResponse)
def get_current_price(
    symbol: str,
    db: Session = Depends(get_db)
):
    """
    gets the current price of an asset

    we query alpha vantage for real-time price.
    the result is cached for 5 minutes.
    """
    market_service = MarketDataService(db)

    price = market_service.get_current_price(symbol)

    if not price:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"could not get price for '{symbol}'. check that the symbol is valid and api keys are configured"
        )

    return CurrentPriceResponse(
        symbol=symbol.upper(),
        price=price,
        timestamp=datetime.utcnow(),
        currency="USD"
    )


@router.get("/prices/{symbol}/historical", response_model=HistoricalPriceResponse)
def get_historical_prices(
    symbol: str,
    days: int = Query(30, ge=1, le=100, description="Número de días de histórico"),
    db: Session = Depends(get_db)
):
    """
    gets historical prices for an asset

    we query alpha vantage and cache the results.
    returns ohlcv data (open, high, low, close, volume).

    params:
    - symbol: asset symbol
    - days: number of history days (default 30, max 100)
    """
    market_service = MarketDataService(db)
    asset_repo = AssetRepository(db)

    # check the asset exists
    asset = asset_repo.get_by_symbol(symbol.upper())
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"activo '{symbol}' no encontrado"
        )

    price_history = market_service.get_historical_prices(symbol, days)

    if not price_history:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"no se pudieron obtener datos historicos para '{symbol}'"
        )

    # build the list of price points
    price_points = [
        PricePoint(
            timestamp=datetime.strptime(p["date"], "%Y-%m-%d"),
            open_price=Decimal(str(p["open"])),
            high_price=Decimal(str(p["high"])),
            low_price=Decimal(str(p["low"])),
            close_price=Decimal(str(p["close"])),
            volume=p["volume"]
        )
        for p in price_history
    ]

    return HistoricalPriceResponse(
        symbol=symbol.upper(),
        currency="USD",
        prices=price_points
    )


# endpoint to create assets (admin/internal)

@router.post("/assets", response_model=AssetInfo, status_code=status.HTTP_201_CREATED)
def create_asset(
    symbol: str = Query(..., min_length=1, max_length=20, description="Símbolo del activo"),
    name: str = Query(..., min_length=1, max_length=255, description="Nombre del activo"),
    asset_type: AssetType = Query(..., description="Tipo de activo"),
    currency: str = Query("USD", min_length=3, max_length=3, description="Moneda (ISO 4217)"),
    exchange: Optional[str] = Query(None, description="Exchange/bolsa"),
    description: Optional[str] = Query(None, description="Descripción"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    creates a new asset in the catalog

    this endpoint is useful for adding assets manually or populating
    the initial catalog.

    normally assets are created automatically when a user registers
    an operation with a new symbol.

    validations:
    - symbol must be unique
    - symbol is converted to uppercase automatically
    """
    asset_repo = AssetRepository(db)

    # check it does not exist already
    existing = asset_repo.get_by_symbol(symbol.upper())
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"el activo '{symbol}' ya existe"
        )

    # create asset
    from app.models.asset import Asset
    asset = Asset(
        symbol=symbol.upper(),
        name=name,
        asset_type=asset_type,
        currency=currency.upper(),
        exchange=exchange,
        description=description
    )

    db.add(asset)
    db.commit()
    db.refresh(asset)

    return AssetInfo(
        symbol=asset.symbol,
        name=asset.name,
        asset_type=asset.asset_type,
        currency=asset.currency,
        exchange=asset.exchange,
        description=asset.description
    )
