"""
rebalancing agent - gap 2 (intelligent systems).

architecture: perception, state representation, reasoning (csp / search), action.
"""
from dataclasses import dataclass


@dataclass
class PortfolioState:
    """current state as perceived by the agent."""
    portfolio_id: int
    current_weights: dict[str, float]   # symbol -> current weight
    target_weights: dict[str, float]    # symbol -> desired weight
    prices: dict[str, float]            # symbol -> latest price
    sentiment_scores: dict[str, float]  # symbol -> sentiment score (-1 to 1)
    constraints: list[dict]             # min/max weight constraints per asset


@dataclass
class RebalancingAction:
    """a single recommended trade action."""
    symbol: str
    action: str        # "buy" | "sell" | "hold"
    delta: float       # weight change
    reasoning: str


class RebalancingAgent:
    """
    intelligent agent that decides how to rebalance a portfolio.

    reasoning loop we follow:
    1. perceive current state (weights, prices, sentiment)
    2. compute deviation from target allocation
    3. apply constraints (csp: min/max per asset, risk tolerance)
    4. generate trade actions via greedy search or constraint solver
    5. return ordered list of actions
    """

    def __init__(self, risk_tolerance: float = 0.5):
        self.risk_tolerance = risk_tolerance

    def perceive(self, raw_data: dict) -> PortfolioState:
        """transforms raw api data into our internal state representation."""
        # TODO: implement state parsing
        raise NotImplementedError

    def reason(self, state: PortfolioState) -> list[RebalancingAction]:
        """
        core reasoning: computes optimal rebalancing actions given the current state.

        we use constraint satisfaction to respect min/max weight limits and
        greedy search to minimize tracking error vs target allocation.
        """
        # TODO: implement csp + search
        raise NotImplementedError

    def act(self, actions: list[RebalancingAction]) -> dict:
        """serializes actions into the api response format."""
        return [
            {
                "symbol": a.symbol,
                "action": a.action,
                "delta": a.delta,
                "reasoning": a.reasoning,
            }
            for a in actions
        ]
