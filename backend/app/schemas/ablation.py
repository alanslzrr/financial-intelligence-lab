"""response schemas for the ablation results endpoint.

these mirror the shape of `resources/datasets/ablation/bootstrap_results.json`
and `resources/datasets/optimization/optimization_metrics.json` produced by
notebook 05 and notebook 03 respectively. the endpoint only serves the
cached artifacts; it does not recompute anything at request time.
"""
from __future__ import annotations

from pydantic import BaseModel


class VariantSummary(BaseModel):
    name: str
    sharpe_point: float | None = None
    sharpe_mean: float | None = None
    sharpe_ci_lower: float | None = None
    sharpe_ci_upper: float | None = None
    sharpe_std: float | None = None
    ann_return: float | None = None
    ann_volatility: float | None = None
    max_drawdown: float | None = None
    sortino_ratio: float | None = None
    calmar_ratio: float | None = None
    total_return: float | None = None
    avg_turnover: float | None = None
    n_rebalances: int | None = None
    n_days: int | None = None


class PairwiseTest(BaseModel):
    pair: str
    question: str | None = None
    sharpe_a: float | None = None
    sharpe_b: float | None = None
    mean_diff: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    p_value: float | None = None
    significant_5pct: bool | None = None


class AblationArtifactSources(BaseModel):
    bootstrap_results: str
    optimization_metrics: str


class AblationResultsResponse(BaseModel):
    variants: list[VariantSummary]
    pairwise_tests: list[PairwiseTest]
    sources: AblationArtifactSources
