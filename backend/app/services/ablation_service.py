"""serves the cached ablation + optimization artifacts.

this service is intentionally read-only and does not trigger any GA or
bootstrap recomputation. its job is to expose what notebooks 03 and 05
already produced so the frontend and the paper can read the same numbers.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.core.paths import DATASETS_ROOT
from app.schemas.ablation import (
    AblationArtifactSources,
    AblationResultsResponse,
    PairwiseTest,
    VariantSummary,
)


BOOTSTRAP_RESULTS_PATH = DATASETS_ROOT / "ablation" / "bootstrap_results.json"
OPTIMIZATION_METRICS_PATH = DATASETS_ROOT / "optimization" / "optimization_metrics.json"


class AblationArtifactsMissing(FileNotFoundError):
    """raised when one or both cached artifacts are not on disk."""


class AblationService:
    def __init__(
        self,
        bootstrap_path: Path = BOOTSTRAP_RESULTS_PATH,
        metrics_path: Path = OPTIMIZATION_METRICS_PATH,
    ) -> None:
        self.bootstrap_path = bootstrap_path
        self.metrics_path = metrics_path

    def _load_json(self, path: Path) -> dict:
        if not path.exists():
            raise AblationArtifactsMissing(str(path))
        return json.loads(path.read_text())

    def results(self) -> AblationResultsResponse:
        bootstrap = self._load_json(self.bootstrap_path)
        metrics = self._load_json(self.metrics_path)

        per_variant = bootstrap.get("per_variant", {}) or {}
        pairwise = bootstrap.get("pairwise", {}) or {}

        variant_names = list({*per_variant.keys(), *metrics.keys()})
        variant_names.sort()

        variants: list[VariantSummary] = []
        for name in variant_names:
            stats = per_variant.get(name, {}) or {}
            metric = metrics.get(name, {}) or {}
            variants.append(
                VariantSummary(
                    name=name,
                    sharpe_point=stats.get("sharpe_point")
                    or metric.get("sharpe_ratio"),
                    sharpe_mean=stats.get("sharpe_mean"),
                    sharpe_ci_lower=stats.get("ci_lower"),
                    sharpe_ci_upper=stats.get("ci_upper"),
                    sharpe_std=stats.get("std"),
                    ann_return=metric.get("ann_return"),
                    ann_volatility=metric.get("ann_volatility"),
                    max_drawdown=metric.get("max_drawdown"),
                    sortino_ratio=metric.get("sortino_ratio"),
                    calmar_ratio=metric.get("calmar_ratio"),
                    total_return=metric.get("total_return"),
                    avg_turnover=metric.get("avg_turnover"),
                    n_rebalances=metric.get("n_rebalances"),
                    n_days=metric.get("n_days"),
                )
            )

        pairwise_tests: list[PairwiseTest] = []
        for pair_name, entry in pairwise.items():
            pairwise_tests.append(
                PairwiseTest(
                    pair=pair_name,
                    question=entry.get("question"),
                    sharpe_a=entry.get("sharpe_a"),
                    sharpe_b=entry.get("sharpe_b"),
                    mean_diff=entry.get("mean_diff"),
                    ci_lower=entry.get("ci_lower"),
                    ci_upper=entry.get("ci_upper"),
                    p_value=entry.get("p_value"),
                    significant_5pct=entry.get("significant_5pct"),
                )
            )

        return AblationResultsResponse(
            variants=variants,
            pairwise_tests=pairwise_tests,
            sources=AblationArtifactSources(
                bootstrap_results=str(self.bootstrap_path),
                optimization_metrics=str(self.metrics_path),
            ),
        )
