from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_current_active_user, get_db
from app.models.user import User
from app.schemas.volatility import VolatilityPredictionRequest, VolatilityPredictionResponse
from app.services.volatility_service import VolatilityService


router = APIRouter()


@router.post("/{symbol}", response_model=VolatilityPredictionResponse)
def predict_volatility(
    symbol: str,
    request: VolatilityPredictionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """predicts 5-day Parkinson volatility using the notebook 04 runtime."""
    try:
        service = VolatilityService(db)
        return service.predict_symbol(symbol, request)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
