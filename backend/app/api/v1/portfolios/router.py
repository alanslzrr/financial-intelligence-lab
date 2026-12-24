"""
portfolio endpoints

we expose:
- GET /: list portfolios for the user
- POST /: create a new portfolio
- GET /{portfolio_id}: get portfolio with positions
- PUT /{portfolio_id}: update portfolio
- DELETE /{portfolio_id}: delete portfolio

all endpoints require authentication and we check ownership
"""
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_db, get_current_active_user
from app.services.portfolio_news_service import PortfolioNewsService
from app.services.portfolio_service import PortfolioService
from app.schemas.news_radar import PortfolioNewsRadarResponse
from app.schemas.portfolio import (
    PortfolioCreate,
    PortfolioUpdate,
    PortfolioResponse,
    PortfolioDetailResponse,
    PortfolioAssetResponse
)
from app.models.user import User
from decimal import Decimal


router = APIRouter(prefix="/portfolios", tags=["Portfolios"])


def _build_portfolio_response(portfolio) -> PortfolioResponse:
    """builds a portfolio response from the orm model"""
    return PortfolioResponse(
        id=portfolio.id,
        user_id=portfolio.user_id,
        name=portfolio.name,
        description=portfolio.description,
        base_currency=portfolio.base_currency,
        total_value=portfolio.total_value or Decimal("0"),
        total_cost=portfolio.total_cost or Decimal("0"),
        total_gain_loss=portfolio.total_gain_loss or Decimal("0"),
        total_gain_loss_percent=portfolio.total_gain_loss_percent or Decimal("0"),
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at
    )


def _build_portfolio_detail_response(portfolio) -> PortfolioDetailResponse:
    """builds a detailed portfolio response including positions"""
    assets = []

    for asset in portfolio.assets:
        position_value = asset.quantity * asset.current_price
        cost_basis = asset.quantity * asset.average_price
        gain_loss = position_value - cost_basis
        gain_loss_percent = (gain_loss / cost_basis * 100) if cost_basis > 0 else Decimal("0")

        assets.append(PortfolioAssetResponse(
            id=asset.id,
            asset_symbol=asset.asset_symbol,
            quantity=asset.quantity,
            average_price=asset.average_price,
            current_price=asset.current_price,
            position_value=position_value,
            gain_loss=gain_loss,
            gain_loss_percent=gain_loss_percent,
            updated_at=asset.updated_at
        ))

    return PortfolioDetailResponse(
        id=portfolio.id,
        user_id=portfolio.user_id,
        name=portfolio.name,
        description=portfolio.description,
        base_currency=portfolio.base_currency,
        total_value=portfolio.total_value or Decimal("0"),
        total_cost=portfolio.total_cost or Decimal("0"),
        total_gain_loss=portfolio.total_gain_loss or Decimal("0"),
        total_gain_loss_percent=portfolio.total_gain_loss_percent or Decimal("0"),
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at,
        assets=assets
    )


@router.get("/", response_model=List[PortfolioResponse])
def list_portfolios(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    lists all portfolios for the authenticated user

    returns portfolios with aggregated metrics.
    does not include individual positions (use GET /{id} for that).
    """
    portfolio_service = PortfolioService(db)
    portfolios = portfolio_service.list_user_portfolios(current_user.id)

    return [_build_portfolio_response(p) for p in portfolios]


@router.post("/", response_model=PortfolioResponse, status_code=status.HTTP_201_CREATED)
def create_portfolio(
    portfolio_data: PortfolioCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    creates a new portfolio for the authenticated user

    validations:
    - name must be unique per user
    - currency must be a 3-letter iso 4217 code

    returns the created portfolio with its assigned id
    """
    portfolio_service = PortfolioService(db)

    try:
        portfolio = portfolio_service.create_portfolio(
            user_id=current_user.id,
            name=portfolio_data.name,
            description=portfolio_data.description,
            base_currency=portfolio_data.base_currency
        )
        return _build_portfolio_response(portfolio)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )


@router.get("/{portfolio_id}", response_model=PortfolioDetailResponse)
def get_portfolio(
    portfolio_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    gets a portfolio with all its positions

    we include portfolio data, aggregated metrics and
    a list of positions with individual metrics.

    validations:
    - portfolio must exist
    - portfolio must belong to the authenticated user
    """
    portfolio_service = PortfolioService(db)
    portfolio = portfolio_service.get_portfolio(portfolio_id)

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="portfolio no encontrado"
        )

    # check ownership
    if portfolio.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="no tienes permiso para ver este portfolio"
        )

    return _build_portfolio_detail_response(portfolio)


@router.put("/{portfolio_id}", response_model=PortfolioResponse)
def update_portfolio(
    portfolio_id: UUID,
    update_data: PortfolioUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    updates an existing portfolio

    we only update the fields that are sent (patch semantics)

    updatable fields:
    - name
    - description
    - base_currency

    validations:
    - portfolio must exist and belong to the user
    - name must be unique per user
    """
    portfolio_service = PortfolioService(db)

    # check existence and ownership
    portfolio = portfolio_service.get_portfolio(portfolio_id)
    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="portfolio no encontrado"
        )

    if portfolio.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="no tienes permiso para modificar este portfolio"
        )

    # update
    try:
        updated = portfolio_service.update_portfolio(
            portfolio_id=portfolio_id,
            name=update_data.name,
            description=update_data.description,
            base_currency=update_data.base_currency,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )

    return _build_portfolio_response(updated)


@router.delete("/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_portfolio(
    portfolio_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    deletes a portfolio along with all its positions and operations

    warning: this action is irreversible

    validations:
    - portfolio must exist and belong to the user
    """
    portfolio_service = PortfolioService(db)

    # check existence and ownership
    portfolio = portfolio_service.get_portfolio(portfolio_id)
    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="portfolio no encontrado"
        )

    if portfolio.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="no tienes permiso para eliminar este portfolio"
        )

    portfolio_service.delete_portfolio(portfolio_id)
    return None


@router.get("/{portfolio_id}/news-radar", response_model=PortfolioNewsRadarResponse)
async def get_portfolio_news_radar(
    portfolio_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    portfolio news radar: live-first feed of recent news ranked by exposure.

    behaviour:
    - direct news per held ticker (top-N by weight, capped to bound API usage)
    - sector expansion via peer tickers from the same sector that the user
      does not hold (capped to the top sectors by weight)
    - finbert sentiment scoring in a single batch pass
    - relevance ranking that combines exposure, recency, directness,
      sentiment intensity and sector weight

    validations:
    - portfolio must exist
    - portfolio must belong to the authenticated user
    """
    portfolio_service = PortfolioService(db)
    portfolio = portfolio_service.get_portfolio(portfolio_id)
    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="portfolio no encontrado"
        )

    if portfolio.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="no tienes permiso para ver este portfolio"
        )

    news_service = PortfolioNewsService(db)
    return await news_service.build_radar(portfolio_id)
