"""we read the portfolio, run the optimizer and return optimal weights"""
from app.ml.portfolio_optimizer import PortfolioOptimizer
from app.schemas.optimization import OptimizationRequest, OptimizationResponse


class OptimizationService:
    def __init__(self):
        self.optimizer = PortfolioOptimizer()

    async def optimize(self, request: OptimizationRequest) -> OptimizationResponse:
        """computes optimal asset allocation for a portfolio"""
        # TODO: fetch returns data, run optimizer, return response
        raise NotImplementedError("OptimizationService not yet implemented")
