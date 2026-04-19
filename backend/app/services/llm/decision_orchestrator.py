"""orchestrates the four llm services over a materialized snapshot.

pattern: DB I/O serial first, then a frozen DecisionContext, then three
services in parallel threads, then the final report synthesizes on the
event loop thread.

we never pass the SQLAlchemy session or ORM objects past the snapshot.
"""
from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from sqlalchemy.orm import Session

from app.agents.rebalancing_agent import RebalancingAgent, RebalancingAction as AgentAction
from app.core.paths import DATASETS_ROOT
from app.schemas.decision import DecisionExplainResponse
from app.schemas.rebalancing import (
    RebalancingAction,
    RebalancingRequest,
    RebalancingResponse,
)
from app.services.llm.bias_gate import BiasGateService
from app.services.llm.context import (
    DecisionContext,
    compute_per_ticker_metrics,
    compute_sector_exposure,
    compute_technicals,
    extract_headlines,
    load_fundamentals,
)
from app.services.llm.devils_advocate import DevilsAdvocateService
from app.services.llm.final_report import FinalReportService
from app.services.llm.timing import TimingService
from app.services.portfolio_news_service import PortfolioNewsService
from app.services.sector_resolver import SectorResolver


logger = logging.getLogger(__name__)


class DecisionOrchestrator: # so first we are building the context and the rebalancing response
    def __init__(self, db: Session) -> None:
        self.db = db

    async def explain(
        self,
        portfolio_id: UUID,
        request: RebalancingRequest,
        user_id: UUID,
    ) -> DecisionExplainResponse:
        # here we are building the context and the rebalancing response
        ctx, rebalancing = await self._build_context_and_rebalancing(
            portfolio_id, request, user_id
        )

        bias_service = BiasGateService()
        timing_service = TimingService()
        devils_service = DevilsAdvocateService()

        bias, timing, devils = await asyncio.gather(
            asyncio.to_thread(bias_service.evaluate, ctx),
            asyncio.to_thread(timing_service.decide, ctx),
            asyncio.to_thread(devils_service.challenge, ctx),
        )

        final = await asyncio.to_thread(
            FinalReportService().compose, ctx, bias, timing, devils
        )

        return DecisionExplainResponse(
            portfolio_id=portfolio_id,
            rebalancing=rebalancing,
            bias_gate=bias,
            timing=timing,
            devils_advocate=devils,
            final_report=final,
        )

    async def _build_context_and_rebalancing( # this function is used to build the context and the rebalancing response
        self,
        portfolio_id: UUID,
        request: RebalancingRequest,
        user_id: UUID,
    ) -> tuple[DecisionContext, RebalancingResponse]:
        agent = RebalancingAgent(db=self.db, risk_tolerance=request.risk_tolerance)
        portfolio = agent.portfolio_repo.get_with_positions(portfolio_id)
        if portfolio is None:
            raise ValueError(f"portfolio {portfolio_id} not found")
        if portfolio.user_id != user_id:
            raise PermissionError("portfolio does not belong to the current user")

        state, actions, optimization = agent.recommend(
            portfolio_id=portfolio_id,
            constraints=[c.model_dump() for c in request.constraints],
            constraints_config=request.constraints_config.model_dump(),
            use_sentiment=request.use_sentiment,
            use_predictions=request.use_predictions,
        )

        radar = None
        try:
            radar = await PortfolioNewsService(self.db).build_radar(portfolio_id)
        except Exception as exc:
            logger.warning("news radar unavailable for /explain: %s", exc)

        headlines = extract_headlines(radar) if radar is not None else {}
        per_ticker_metrics = compute_per_ticker_metrics(state.returns)
        technicals = compute_technicals(state.ohlcv_frames)
        fundamentals = load_fundamentals(
            DATASETS_ROOT / "fundamentals" / "fundamentals.json",
            state.symbols,
        )

        resolver = SectorResolver()
        sector_by_ticker = {
            symbol: (resolver.get_sector_sync(symbol) or "Unknown")
            for symbol in state.symbols
        }
        sector_exposure = compute_sector_exposure(
            optimization["weights"], sector_by_ticker
        )

        constraints_cfg = optimization.get("constraints", {})

        ctx = DecisionContext(
            portfolio_id=portfolio_id,
            symbols=list(state.symbols),
            current_weights=dict(state.current_weights),
            target_weights=dict(optimization["weights"]),
            per_ticker_metrics=per_ticker_metrics,
            sentiment=dict(state.sentiment_scores),
            prediction=dict(state.prediction_scores),
            headlines_by_ticker=headlines,
            technicals_by_ticker=technicals,
            fundamentals_by_ticker=fundamentals,
            sector_by_ticker=sector_by_ticker,
            sector_exposure=sector_exposure,
            max_weight_per_sector=float(
                constraints_cfg.get("max_weight_per_sector", 0.40)
            ),
            max_weight_per_asset=float(
                constraints_cfg.get("max_weight_per_asset", 0.25)
            ),
            global_sharpe=optimization.get("sharpe_ratio"),
            constraint_violations=list(
                optimization.get("constraint_violations", []) or []
            ),
        )

        rebalancing = _build_rebalancing_response(
            portfolio_id=portfolio_id,
            actions=actions,
            optimization=optimization,
        )

        return ctx, rebalancing


def _build_rebalancing_response( # this function is used to build the rebalancing response
    *,
    portfolio_id: UUID,
    actions: list[AgentAction],
    optimization: dict,
) -> RebalancingResponse:
    signals = optimization.get("signals", {}) or {}
    active_signals = ["technical"]
    if any(v != 0.0 for v in (signals.get("sentiment", {}) or {}).values()):
        active_signals.append("sentiment")
    if any(v != 0.0 for v in (signals.get("prediction", {}) or {}).values()):
        active_signals.append("prediction")

    sharpe_before = optimization.get("current_sharpe_ratio")
    sharpe_after = optimization.get("sharpe_ratio")
    constraints_ok = optimization.get("all_constraints_satisfied", True)
    solver_status = optimization.get("solver_status")
    constraint_violations = list(optimization.get("constraint_violations", []) or [])
    constraint_check_passed = optimization.get(
        "constraint_check_passed", constraints_ok
    )

    parts = [
        "Optimization objective: maximize Sharpe ratio.",
        f"Signals used: {', '.join(active_signals)}.",
    ]
    if sharpe_before is not None and sharpe_after is not None:
        direction = "improves" if sharpe_after > sharpe_before else "decreases"
        parts.append(
            f"Sharpe ratio {direction} from {sharpe_before:.3f} to {sharpe_after:.3f}."
        )
    if not constraints_ok:
        parts.append("Some constraints could not be fully certified.")

    return RebalancingResponse(
        portfolio_id=portfolio_id,
        actions=[
            RebalancingAction(
                symbol=a.symbol,
                current_weight=a.current_weight,
                target_weight=a.target_weight,
                action=a.action,
                delta=a.delta,
            )
            for a in actions
        ],
        expected_return=optimization.get("expected_annual_return"),
        expected_risk=optimization.get("expected_annual_volatility"),
        sharpe_before=sharpe_before,
        sharpe_after=sharpe_after,
        signals_used=active_signals,
        all_constraints_satisfied=constraints_ok,
        objective="sharpe",
        reasoning=" ".join(parts),
        solver_status=solver_status,
        constraint_violations=constraint_violations,
        constraint_check_passed=constraint_check_passed,
    )
