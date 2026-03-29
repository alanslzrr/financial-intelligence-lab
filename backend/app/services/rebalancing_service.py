"""we read the portfolio, call the agent and return recommendations"""
from app.agents.rebalancing_agent import RebalancingAgent
from app.schemas.rebalancing import RebalancingRequest, RebalancingResponse


class RebalancingService:
    def __init__(self):
        self.agent = RebalancingAgent()

    async def rebalance(self, request: RebalancingRequest) -> RebalancingResponse:
        """runs the rebalancing agent and returns recommended actions"""
        # TODO: fetch current portfolio state from repository, then call agent
        raise NotImplementedError("RebalancingService not yet implemented")
