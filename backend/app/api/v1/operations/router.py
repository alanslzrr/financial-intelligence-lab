"""
operation endpoints

we expose:
- GET /: list operations for a portfolio with filters
- POST /: create a new operation (buy/sell)
- GET /{operation_id}: get operation detail
- PUT /{operation_id}: update an operation (only notes and date)
- GET /stats/{portfolio_id}: portfolio statistics

all endpoints require authentication and we check portfolio ownership
"""
from typing import List, Optional
from uuid import UUID
from datetime import date
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_db, get_current_active_user
from app.services.portfolio_service import PortfolioService
from app.services.operation_service import OperationService
from app.schemas.operation import (
    OperationCreate,
    OperationUpdate,
    OperationResponse
)
from app.models.user import User
from app.models.operation import OperationType


router = APIRouter(prefix="/operations", tags=["Operaciones"])


def _verify_portfolio_ownership(portfolio_service: PortfolioService,
                                  portfolio_id: UUID,
                                  user_id: UUID) -> None:
    """checks that the portfolio exists and belongs to the user"""
    portfolio = portfolio_service.get_portfolio(portfolio_id)
    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="portfolio no encontrado"
        )
    if portfolio.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="no tienes permiso para operar en este portfolio"
        )


def _build_operation_response(operation) -> OperationResponse:
    """builds an operation response from the orm model"""
    return OperationResponse(
        id=operation.id,
        portfolio_id=operation.portfolio_id,
        asset_symbol=operation.asset_symbol,
        operation_type=operation.operation_type,
        quantity=operation.quantity,
        price=operation.price,
        fees=operation.fees,
        total_amount=operation.total_amount,
        operation_date=operation.operation_date,
        notes=operation.notes,
        created_at=operation.created_at,
        updated_at=operation.updated_at
    )


@router.get("/", response_model=List[OperationResponse])
def list_operations(
    portfolio_id: UUID,
    asset_symbol: Optional[str] = Query(None, description="Filtrar por símbolo"),
    operation_type: Optional[OperationType] = Query(None, description="Filtrar por tipo (BUY/SELL)"),
    date_from: Optional[date] = Query(None, description="Fecha inicio (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Fecha fin (YYYY-MM-DD)"),
    skip: int = Query(0, ge=0, description="Registros a saltar"),
    limit: int = Query(100, ge=1, le=500, description="Máximo de registros"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    lists operations for a portfolio with optional filters

    available filters:
    - asset_symbol: filter by asset
    - operation_type: BUY or SELL
    - date_from/date_to: date range

    pagination:
    - skip: records to skip
    - limit: max records (up to 500)

    results are sorted by date descending (newest first)
    """
    portfolio_service = PortfolioService(db)
    operation_service = OperationService(db)

    # check ownership
    _verify_portfolio_ownership(portfolio_service, portfolio_id, current_user.id)

    # filter operations
    operations = operation_service.filter_operations(
        portfolio_id=portfolio_id,
        asset_symbol=asset_symbol,
        operation_type=operation_type,
        date_from=date_from,
        date_to=date_to,
        skip=skip,
        limit=limit
    )

    return [_build_operation_response(op) for op in operations]


@router.post("/", response_model=OperationResponse, status_code=status.HTTP_201_CREATED)
def create_operation(
    operation_data: OperationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    creates a new buy or sell operation

    for BUY:
    - we create or update the asset position
    - we calculate the weighted average price

    for SELL:
    - we check there is enough quantity
    - we reduce the position
    - we keep the average price

    total_amount calculation:
    - BUY: quantity * price + fees
    - SELL: quantity * price - fees
    """
    portfolio_service = PortfolioService(db)

    # check ownership
    _verify_portfolio_ownership(portfolio_service, operation_data.portfolio_id, current_user.id)

    try:
        operation = portfolio_service.add_operation(
            portfolio_id=operation_data.portfolio_id,
            asset_symbol=operation_data.asset_symbol,
            operation_type=operation_data.operation_type,
            quantity=operation_data.quantity,
            price=operation_data.price,
            fees=operation_data.fees,
            operation_date=operation_data.operation_date,
            notes=operation_data.notes
        )
        return _build_operation_response(operation)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/stats/{portfolio_id}")
def get_portfolio_statistics(
    portfolio_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    gets operation statistics for a portfolio

    includes:
    - total_operations: total count
    - total_buys/total_sells: count by type
    - total_invested: sum of buys
    - total_withdrawn: sum of sells
    - total_fees: fees paid
    - unique_assets: number of distinct assets
    """
    portfolio_service = PortfolioService(db)
    operation_service = OperationService(db)

    # check ownership
    _verify_portfolio_ownership(portfolio_service, portfolio_id, current_user.id)

    stats = operation_service.get_portfolio_statistics(portfolio_id)

    # convert decimals to strings for json
    return {
        "total_operations": stats["total_operations"],
        "total_buys": stats["total_buys"],
        "total_sells": stats["total_sells"],
        "total_invested": str(stats["total_invested"]),
        "total_withdrawn": str(stats["total_withdrawn"]),
        "total_fees": str(stats["total_fees"]),
        "unique_assets": stats["unique_assets"]
    }


@router.get("/{operation_id}", response_model=OperationResponse)
def get_operation(
    operation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    gets the detail of a specific operation

    we check that the operation belongs to one of the user portfolios
    """
    portfolio_service = PortfolioService(db)
    operation_service = OperationService(db)

    operation = operation_service.get_operation(operation_id)

    if not operation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="operacion no encontrada"
        )

    # check portfolio ownership
    _verify_portfolio_ownership(portfolio_service, operation.portfolio_id, current_user.id)

    return _build_operation_response(operation)


@router.put("/{operation_id}", response_model=OperationResponse)
def update_operation(
    operation_id: UUID,
    update_data: OperationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    updates an existing operation

    we can only update:
    - notes
    - operation_date

    financial values (quantity, price, fees) are immutable
    to keep the history integrity
    """
    portfolio_service = PortfolioService(db)
    operation_service = OperationService(db)

    operation = operation_service.get_operation(operation_id)

    if not operation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="operacion no encontrada"
        )

    # check ownership
    _verify_portfolio_ownership(portfolio_service, operation.portfolio_id, current_user.id)

    updated = operation_service.update_operation(
        operation_id=operation_id,
        operation_date=update_data.operation_date,
        notes=update_data.notes,
    )
    return _build_operation_response(updated)
