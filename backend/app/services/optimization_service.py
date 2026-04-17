"""portfolio optimization service."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.agents.rebalancing_agent import RebalancingAgent
from app.schemas.optimization import AssetWeight, OptimizationRequest, OptimizationResponse


class OptimizationService:
    def __init__(self, db: Session):
        self.db = db

    def optimize_portfolio(
        self,
        portfolio_id: UUID,
        request: OptimizationRequest,
        user_id: UUID | None = None,
    ) -> OptimizationResponse:
        agent = RebalancingAgent(db=self.db, risk_tolerance=0.5)
        portfolio = agent.portfolio_repo.get_with_positions(portfolio_id)
        if portfolio is None:
            raise ValueError(f"portfolio {portfolio_id} not found")
        if user_id is not None and portfolio.user_id != user_id:
            raise PermissionError("portfolio does not belong to the current user")

        state = agent.perceive(
            portfolio_id=portfolio_id,
            constraints=[],
            use_sentiment=True,
            use_predictions=True,
        )
        result = agent.optimize_state(
            state=state,
            risk_free_rate=request.risk_free_rate,
            objective=request.objective,
        )

        return OptimizationResponse(
            portfolio_id=portfolio_id,
            weights=[
                AssetWeight(symbol=symbol, weight=weight)
                for symbol, weight in result["weights"].items()
            ],
            expected_annual_return=result["expected_annual_return"],
            expected_annual_volatility=result["expected_annual_volatility"],
            sharpe_ratio=result["sharpe_ratio"],
            solver_status=result.get("solver_status"),
            constraint_violations=result.get("constraint_violations", []),
            constraint_check_passed=result.get("constraint_check_passed", True),
        )
