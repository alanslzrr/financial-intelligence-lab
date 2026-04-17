from uuid import UUID

from pydantic import BaseModel, Field


class OptimizationRequest(BaseModel):
    portfolio_id: UUID | None = None
    risk_free_rate: float = 0.02
    objective: str = "sharpe"            # "sharpe" | "min_variance" | "max_return"


class AssetWeight(BaseModel):
    symbol: str
    weight: float


class OptimizationResponse(BaseModel):
    portfolio_id: UUID
    algorithm: str = "genetic"           # only genetic GA + CSP repair is implemented today
    weights: list[AssetWeight]
    expected_annual_return: float
    expected_annual_volatility: float
    sharpe_ratio: float
    solver_status: str | None = None
    constraint_violations: list[str] = Field(default_factory=list)
    constraint_check_passed: bool = True
