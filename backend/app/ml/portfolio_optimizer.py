"""
portfolio optimizer - gap 3 (advanced ml).

we use genetic algorithm and pso for mean-variance optimization.
"""
import os


class PortfolioOptimizer:
    """
    optimizes portfolio weights to maximize the sharpe ratio (or other objectives).

    algorithms we support:
    - genetic: differential evolution via scipy or deap
    - pso: particle swarm optimization via pyswarm

    inputs: historical returns matrix (n_days x n_assets)
    outputs: optimal weight vector (n_assets,), expected return, volatility, sharpe
    """

    def __init__(self):
        self.algorithm = os.getenv("OPTIMIZATION_ALGORITHM", "genetic")
        self.generations = int(os.getenv("OPTIMIZATION_GENERATIONS", "100"))

    def optimize(
        self,
        returns,            # np.ndarray shape (n_days, n_assets)
        symbols: list[str],
        risk_free_rate: float = 0.02,
        objective: str = "sharpe",
        constraints: list[dict] | None = None,
    ) -> dict:
        """
        runs the optimization algorithm and returns optimal weights.

        returns:
            {
                "weights": {symbol: weight, ...},
                "expected_annual_return": float,
                "expected_annual_volatility": float,
                "sharpe_ratio": float,
            }
        """
        raise NotImplementedError("PortfolioOptimizer.optimize not yet implemented")

    def _sharpe(self, weights, mean_returns, cov_matrix, risk_free_rate: float) -> float:
        """computes negative sharpe ratio (for minimization)."""
        import numpy as np
        portfolio_return = np.dot(weights, mean_returns) * 252
        portfolio_vol = np.sqrt(weights @ cov_matrix @ weights) * np.sqrt(252)
        return -(portfolio_return - risk_free_rate) / portfolio_vol
