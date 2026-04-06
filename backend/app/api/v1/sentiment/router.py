from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_current_active_user, get_db
from app.models.user import User
from app.schemas.sentiment import SentimentResponse
from app.services.sentiment_service import SentimentService


router = APIRouter()


@router.get("/{symbol}", response_model=SentimentResponse)
async def get_sentiment(
    symbol: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """gets the sentiment score for a stock symbol based on recent news."""
    service = SentimentService(db)
    return await service.get_symbol_sentiment(symbol)


@router.get("/portfolio/{portfolio_id}")
async def get_portfolio_sentiment(
    portfolio_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """gets aggregated sentiment for all assets in a portfolio."""
    try:
        service = SentimentService(db)
        portfolio = service.portfolio_repo.get_with_positions(portfolio_id)
        if portfolio is None:
            raise ValueError(f"portfolio {portfolio_id} not found")
        if portfolio.user_id != current_user.id:
            raise PermissionError("portfolio does not belong to the current user")
        return await service.get_portfolio_sentiment(portfolio_id)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
