from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_current_active_user, get_db
from app.models.user import User
from app.schemas.optimization import OptimizationRequest, OptimizationResponse
from app.schemas.prediction import PredictionRequest, PredictionResponse, PredictionReturnResponse
from app.services.optimization_service import OptimizationService
from app.services.prediction_service import PredictionService


router = APIRouter()


@router.post("/{symbol}", response_model=PredictionResponse)
def predict_price(
    symbol: str,
    request: PredictionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """predicts future prices for a symbol using the notebook 02 runtime."""
    try:
        service = PredictionService(db)
        return service.predict_symbol(symbol, request)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/{symbol}/return", response_model=PredictionReturnResponse)
def predict_return(
    symbol: str,
    request: PredictionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """returns the raw 5-day forward return prediction from notebook 02."""
    try:
        service = PredictionService(db)
        return service.predict_symbol_return(symbol, request)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/optimization/{portfolio_id}", response_model=OptimizationResponse)
def optimize_portfolio(
    portfolio_id: UUID,
    request: OptimizationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """computes optimal asset weights for a portfolio."""
    try:
        service = OptimizationService(db)
        return service.optimize_portfolio(
            portfolio_id=portfolio_id,
            request=request,
            user_id=current_user.id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
