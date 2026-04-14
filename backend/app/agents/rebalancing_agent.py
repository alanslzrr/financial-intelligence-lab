"""
rebalancing agent runtime.

this agent is the orchestrator that binds:
- current portfolio state from the database
- market data and recent returns
- notebook-derived sentiment and prediction signals
- GA + CP-SAT optimization
"""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import pandas as pd
from sqlalchemy.orm import Session

from app.ml.portfolio_optimizer import PortfolioOptimizer
from app.ml.price_predictor import PricePredictor
from app.repositories.portfolio import PortfolioRepository
from app.services.data_loader import load_ohlcv_frame
from app.services.market_service import MarketDataService
from app.services.sentiment_service import SentimentService


@dataclass
class PortfolioState:
    portfolio_id: UUID
    symbols: list[str]
    current_weights: dict[str, float]
    prices: dict[str, float]
    sentiment_scores: dict[str, float]
    prediction_scores: dict[str, float]
    constraints: list[dict]
    constraints_config: dict
    returns: pd.DataFrame
    ohlcv_frames: dict[str, pd.DataFrame]


@dataclass
class RebalancingAction:
    symbol: str
    current_weight: float
    target_weight: float
    action: str
    delta: float


class RebalancingAgent:
    def __init__(self, db: Session, risk_tolerance: float = 0.5):
        self.db = db
        self.risk_tolerance = float(min(max(risk_tolerance, 0.0), 1.0))
        self.portfolio_repo = PortfolioRepository(db)
        self.market_service = MarketDataService(db)
        self.sentiment_service = SentimentService(db)
        self.price_predictor = PricePredictor()
        self.optimizer = PortfolioOptimizer()
        self.last_optimization_result: dict | None = None

    def _position_value(self, position, fallback_price: float) -> float:
        price = float(position.current_price or 0) or fallback_price
        return float(position.quantity) * price

    def perceive(
        self,
        portfolio_id: UUID,
        constraints: list[dict] | None = None,
        constraints_config: dict | None = None,
        use_sentiment: bool = True,
        use_predictions: bool = True,
    ) -> PortfolioState:
        portfolio = self.portfolio_repo.get_with_positions(portfolio_id)
        if portfolio is None:
            raise ValueError(f"portfolio {portfolio_id} not found")
        if not portfolio.assets:
            raise ValueError(f"portfolio {portfolio_id} has no positions")

        prices: dict[str, float] = {}
        ohlcv_frames: dict[str, pd.DataFrame] = {}
        position_values: dict[str, float] = {}

        for position in portfolio.assets:
            symbol = position.asset_symbol.upper()
            ohlcv_frame = load_ohlcv_frame(symbol, self.market_service, days=400)
            if ohlcv_frame.empty:
                continue

            latest_price = float(position.current_price or 0) or float(ohlcv_frame["close"].iloc[-1])
            prices[symbol] = latest_price
            ohlcv_frames[symbol] = ohlcv_frame
            position_values[symbol] = self._position_value(position, latest_price)

        if not ohlcv_frames:
            raise ValueError("no market history available for portfolio positions")

        total_value = sum(position_values.values())
        if total_value <= 0:
            n_assets = max(1, len(position_values))
            current_weights = {symbol: 1.0 / n_assets for symbol in position_values}
        else:
            current_weights = {
                symbol: value / total_value
                for symbol, value in position_values.items()
            }

        returns = pd.DataFrame(
            {
                symbol: frame["close"].pct_change()
                for symbol, frame in ohlcv_frames.items()
            }
        ).dropna(how="all")

        sentiment_scores: dict[str, float] = {}
        if use_sentiment:
            for symbol in ohlcv_frames:
                response = self.sentiment_service.get_symbol_sentiment_sync(symbol, limit=10)
                sentiment_scores[symbol] = response.overall_score

        prediction_scores: dict[str, float] = {}
        if use_predictions:
            for symbol, frame in ohlcv_frames.items():
                prediction = self.price_predictor.predict_return(symbol, frame)
                prediction_scores[symbol] = prediction.predicted_return_5d

        return PortfolioState(
            portfolio_id=portfolio_id,
            symbols=list(ohlcv_frames.keys()),
            current_weights=current_weights,
            prices=prices,
            sentiment_scores=sentiment_scores,
            prediction_scores=prediction_scores,
            constraints=constraints or [],
            constraints_config=dict(constraints_config or {}),
            returns=returns,
            ohlcv_frames=ohlcv_frames,
        )

    def optimize_state(
        self,
        state: PortfolioState,
        risk_free_rate: float = 0.02,
        objective: str = "sharpe",
    ) -> dict:
        # start from the structural constraints that came in the request
        # (max_weight_per_asset, max_turnover, max_assets, etc.). unknown
        # keys are ignored by the optimizer normalizer.
        optimization_constraints: dict = dict(state.constraints_config or {})
        optimization_constraints.update(
            {
                "per_asset": {
                    item["symbol"].upper(): {
                        "min_weight": float(item.get("min_weight", 0.0)),
                        "max_weight": float(item.get("max_weight", 1.0)),
                    }
                    for item in state.constraints
                },
                "current_weights": state.current_weights,
                "signals": {
                    "sentiment": state.sentiment_scores,
                    "prediction": state.prediction_scores,
                },
                "risk_tolerance": self.risk_tolerance,
            }
        )

        result = self.optimizer.optimize(
            returns=state.returns,
            symbols=state.symbols,
            risk_free_rate=risk_free_rate,
            objective=objective,
            constraints=optimization_constraints,
        )
        self.last_optimization_result = result
        return result

    def reason(
        self,
        state: PortfolioState,
        risk_free_rate: float = 0.02,
        objective: str = "sharpe",
    ) -> list[RebalancingAction]:
        optimization_result = self.optimize_state(
            state,
            risk_free_rate=risk_free_rate,
            objective=objective,
        )
        target_weights = optimization_result["weights"]
        actions: list[RebalancingAction] = []

        for symbol in state.symbols:
            current_weight = float(state.current_weights.get(symbol, 0.0))
            target_weight = float(target_weights.get(symbol, 0.0))
            delta = target_weight - current_weight

            if abs(delta) < 0.005:
                action = "hold"
            elif delta > 0:
                action = "buy"
            else:
                action = "sell"

            actions.append(
                RebalancingAction(
                    symbol=symbol,
                    current_weight=current_weight,
                    target_weight=target_weight,
                    action=action,
                    delta=delta,
                )
            )

        return actions

    def act(self, actions: list[RebalancingAction]) -> list[dict]:
        return [
            {
                "symbol": action.symbol,
                "current_weight": action.current_weight,
                "target_weight": action.target_weight,
                "action": action.action,
                "delta": action.delta,
            }
            for action in actions
        ]

    def recommend(
        self,
        portfolio_id: UUID,
        constraints: list[dict] | None = None,
        constraints_config: dict | None = None,
        use_sentiment: bool = True,
        use_predictions: bool = True,
        risk_free_rate: float = 0.02,
        objective: str = "sharpe",
    ) -> tuple[PortfolioState, list[RebalancingAction], dict]:
        state = self.perceive(
            portfolio_id=portfolio_id,
            constraints=constraints,
            constraints_config=constraints_config,
            use_sentiment=use_sentiment,
            use_predictions=use_predictions,
        )
        actions = self.reason(
            state,
            risk_free_rate=risk_free_rate,
            objective=objective,
        )
        optimization_result = self.last_optimization_result or {}
        return state, actions, optimization_result
