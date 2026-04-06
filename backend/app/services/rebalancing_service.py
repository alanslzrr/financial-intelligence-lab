"""rebalancing service."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.agents.rebalancing_agent import RebalancingAgent
from app.models.rebalancing_recommendation import RebalancingRecommendation
from app.schemas.rebalancing import RebalancingRequest, RebalancingResponse, RebalancingAction


class RebalancingService:
    def __init__(self, db: Session):
        self.db = db

    def rebalance(
        self,
        portfolio_id: UUID,
        request: RebalancingRequest,
        user_id: UUID | None = None,
    ) -> RebalancingResponse:
        agent = RebalancingAgent(db=self.db, risk_tolerance=request.risk_tolerance)
        portfolio = agent.portfolio_repo.get_with_positions(portfolio_id)
        if portfolio is None:
            raise ValueError(f"portfolio {portfolio_id} not found")
        if user_id is not None and portfolio.user_id != user_id:
            raise PermissionError("portfolio does not belong to the current user")

        state, actions, optimization = agent.recommend(
            portfolio_id=portfolio_id,
            constraints=[constraint.model_dump() for constraint in request.constraints],
            use_sentiment=request.use_sentiment,
            use_predictions=request.use_predictions,
        )

        serialized_actions = agent.act(actions)
        recommendation = RebalancingRecommendation(
            portfolio_id=portfolio_id,
            current_weights=state.current_weights,
            recommended_weights=optimization["weights"],
            trades=serialized_actions,
            signals_used=optimization["signals"],
            constraints_config=optimization["constraints"],
            all_constraints_satisfied=optimization["all_constraints_satisfied"],
            solver_time_ms=optimization["solver_time_ms"],
            sharpe_before=optimization["current_sharpe_ratio"],
            sharpe_after=optimization["sharpe_ratio"],
            status="completed",
        )
        self.db.add(recommendation)
        self.db.commit()

        return RebalancingResponse(
            portfolio_id=portfolio_id,
            actions=[RebalancingAction(**action) for action in serialized_actions],
            expected_return=optimization["expected_annual_return"],
            expected_risk=optimization["expected_annual_volatility"],
            reasoning=(
                "Target weights were generated with the GA + CP-SAT pipeline using "
                "technical momentum plus the available sentiment and price signals."
            ),
        )
