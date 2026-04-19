from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_current_active_user, get_db
from app.models.user import User
from app.schemas.decision import DecisionExplainResponse
from app.schemas.rebalancing import RebalancingRequest, RebalancingResponse
from app.services.llm.decision_orchestrator import DecisionOrchestrator
from app.services.rebalancing_service import RebalancingService


router = APIRouter()


@router.post("/{portfolio_id}", response_model=RebalancingResponse)
def rebalance_portfolio(
    portfolio_id: UUID,
    request: RebalancingRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """runs the rebalancing agent on a portfolio and returns recommended actions."""
    try:
        service = RebalancingService(db)
        return service.rebalance(
            portfolio_id=portfolio_id,
            request=request,
            user_id=current_user.id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{portfolio_id}/explain", response_model=DecisionExplainResponse)
async def explain_rebalance(
    portfolio_id: UUID,
    request: RebalancingRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    explains the rebalancing decision with four blocks:
    bias gate, timing per ticker, devil's advocate, final report.
    """
    try:
        orchestrator = DecisionOrchestrator(db)
        return await orchestrator.explain(
            portfolio_id=portfolio_id,
            request=request,
            user_id=current_user.id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
