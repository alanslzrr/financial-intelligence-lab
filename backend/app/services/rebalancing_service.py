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
            constraints_config=request.constraints_config.model_dump(),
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

        # determine which signals contributed
        signals = optimization.get("signals", {})
        active_signals = ["technical"]
        if any(v != 0.0 for v in (signals.get("sentiment", {}) or {}).values()):
            active_signals.append("sentiment")
        if any(v != 0.0 for v in (signals.get("prediction", {}) or {}).values()):
            active_signals.append("prediction")

        sharpe_before = optimization.get("current_sharpe_ratio")
        sharpe_after = optimization.get("sharpe_ratio")
        constraints_ok = optimization.get("all_constraints_satisfied", True)
        solver_status = optimization.get("solver_status")
        constraint_violations = optimization.get("constraint_violations", [])
        constraint_check_passed = optimization.get("constraint_check_passed", constraints_ok)

        # build dynamic reasoning
        signal_text = ", ".join(active_signals)
        parts = ["Optimization objective: maximize Sharpe ratio."]
        parts.append(f"Signals used: {signal_text}.")
        if sharpe_before is not None and sharpe_after is not None:
            direction = "improves" if sharpe_after > sharpe_before else "decreases"
            parts.append(
                f"Sharpe ratio {direction} from {sharpe_before:.3f} to {sharpe_after:.3f}."
            )
        if not constraints_ok:
            parts.append("Some constraints could not be fully certified.")
        reasoning = " ".join(parts)

        return RebalancingResponse(
            portfolio_id=portfolio_id,
            actions=[RebalancingAction(**action) for action in serialized_actions],
            expected_return=optimization["expected_annual_return"],
            expected_risk=optimization["expected_annual_volatility"],
            sharpe_before=sharpe_before,
            sharpe_after=sharpe_after,
            signals_used=active_signals,
            all_constraints_satisfied=constraints_ok,
            objective="sharpe",
            reasoning=reasoning,
            solver_status=solver_status,
            constraint_violations=constraint_violations,
            constraint_check_passed=constraint_check_passed,
        )
