from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID


class AllocationConstraint(BaseModel):
    symbol: str
    min_weight: float = 0.0
    max_weight: float = 1.0


class ConstraintsConfig(BaseModel):
    max_weight_per_asset: float = Field(default=0.25, ge=0.01, le=1.0)
    min_weight_per_asset: float = Field(default=0.03, ge=0.0, le=0.5)
    max_weight_per_sector: float = Field(default=0.40, ge=0.05, le=1.0)
    max_turnover: float = Field(default=0.30, ge=0.0, le=1.0)
    max_assets: int = Field(default=20, ge=1, le=100)


class RebalancingRequest(BaseModel):
    portfolio_id: UUID | None = None
    risk_tolerance: float = Field(default=0.5, ge=0.0, le=1.0)
    constraints: list[AllocationConstraint] = Field(default_factory=list)
    constraints_config: ConstraintsConfig = Field(default_factory=ConstraintsConfig)
    use_sentiment: bool = True
    use_predictions: bool = True


class RebalancingAction(BaseModel):
    symbol: str
    current_weight: float
    target_weight: float
    action: str
    delta: float


class RebalancingResponse(BaseModel):
    portfolio_id: UUID
    actions: list[RebalancingAction]
    expected_return: float | None = None
    expected_risk: float | None = None
    sharpe_before: float | None = None
    sharpe_after: float | None = None
    signals_used: list[str] = Field(default_factory=list)
    all_constraints_satisfied: bool = True
    objective: str = "sharpe"
    reasoning: str | None = None
    solver_status: str | None = None
    constraint_violations: list[str] = Field(default_factory=list)
    constraint_check_passed: bool = True


class RebalancingRecommendationOut(BaseModel):
    id: UUID
    portfolio_id: UUID
    current_weights: dict
    recommended_weights: dict
    trades: list[dict]
    all_constraints_satisfied: bool
    solver_time_ms: int | None
    sharpe_before: float | None
    sharpe_after: float | None
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class RebalancingTaskResponse(BaseModel):
    task_id: str
    status: str
    message: str
