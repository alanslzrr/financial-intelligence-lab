"""
portfolio optimizer runtime for notebook 03.

the production path keeps the notebook's main shape:
- technical/sentiment/prediction signals
- Ledoit-Wolf covariance
- GA search
- CP-SAT repair for hard constraints

GA tuning note
==============
the notebook 03 experiment runs a
*full* GA (~300 generations / 200 population / patience 50) to validate
the ablation, that configuration is intentionally heavier and is not used
at request time. keep the two sides independent on purpose — tightening
backend defaults degrades the /rebalancing endpoint response time.

see ``config/README.md`` ("optimizer tuning") for the full explanation.
"""
from __future__ import annotations

import json
import logging
import math
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from ortools.sat.python import cp_model
from sklearn.covariance import LedoitWolf

from app.core.paths import DATASETS_ROOT


logger = logging.getLogger(__name__)


SCALE = 10_000
# defaults mirror ConstraintsConfig (schemas/rebalancing.py) so any field
# omitted from a RebalancingRequest falls back to the same value the API
# schema declares. do not edit one side without the other.
DEFAULT_CONSTRAINTS = {
    "max_weight_per_asset": 0.25,
    "min_weight_per_asset": 0.03,
    "max_weight_per_sector": 0.40,
    "max_assets": 20,
    "max_turnover": 0.30,
}


class PortfolioOptimizer:
    def __init__(self) -> None:
        # GA defaults target api latency (fast mode). notebook 03 overrides
        # these for experiment runs via its own constants, not this class.
        self.algorithm = os.getenv("OPTIMIZATION_ALGORITHM", "genetic")
        self.generations = int(os.getenv("OPTIMIZATION_GENERATIONS", "120"))
        self.population_size = int(os.getenv("OPTIMIZATION_POPULATION", "120"))
        self.patience = int(os.getenv("OPTIMIZATION_PATIENCE", "25"))
        self.random_seed = int(os.getenv("OPTIMIZATION_RANDOM_SEED", "42"))
        self.metadata_path = DATASETS_ROOT / "metadata" / "experiment_metadata.json"
        self.fundamentals_path = DATASETS_ROOT / "fundamentals" / "fundamentals.json"
        self.universe, self.ticker_to_sector = self._load_universe_and_sectors()

    def _load_universe_and_sectors(self) -> tuple[list[str], dict[str, str]]:
        if self.metadata_path.exists():
            metadata = json.loads(self.metadata_path.read_text())
            universe = [ticker.upper() for ticker in metadata.get("universe", {}).keys()]
            ticker_to_sector = {
                ticker.upper(): info.get("sector", "Unknown")
                for ticker, info in metadata.get("universe", {}).items()
            }
            if universe:
                return universe, ticker_to_sector

        if self.fundamentals_path.exists():
            fundamentals = json.loads(self.fundamentals_path.read_text())
            universe = [ticker.upper() for ticker in fundamentals.keys()]
            ticker_to_sector = {
                ticker.upper(): info.get("sector", "Unknown")
                for ticker, info in fundamentals.items()
            }
            return universe, ticker_to_sector

        return [], {}

    def _coerce_returns(self, returns: Any, symbols: list[str]) -> pd.DataFrame:
        if isinstance(returns, pd.DataFrame):
            frame = returns.copy()
        else:
            frame = pd.DataFrame(returns, columns=symbols)

        if "date" in frame.columns:
            frame["date"] = pd.to_datetime(frame["date"], utc=False)
            frame = frame.set_index("date")

        frame.columns = [str(column).upper() for column in frame.columns]
        frame = frame.reindex(columns=[symbol.upper() for symbol in symbols])
        return frame.dropna(how="all")

    def _normalize_constraints(self, constraints: dict | list[dict] | None) -> dict:
        normalized = dict(DEFAULT_CONSTRAINTS)
        normalized["per_asset"] = {}
        normalized["signals"] = {}
        normalized["current_weights"] = {}
        normalized["risk_tolerance"] = 0.5

        if constraints is None:
            return normalized

        if isinstance(constraints, list):
            normalized["per_asset"] = {
                item["symbol"].upper(): {
                    "min_weight": float(item.get("min_weight", normalized["min_weight_per_asset"])),
                    "max_weight": float(item.get("max_weight", normalized["max_weight_per_asset"])),
                }
                for item in constraints
            }
            return normalized

        for key in [
            "max_weight_per_asset",
            "min_weight_per_asset",
            "max_weight_per_sector",
            "max_assets",
            "max_turnover",
            "risk_tolerance",
        ]:
            if key in constraints and constraints[key] is not None:
                normalized[key] = constraints[key]

        normalized["signals"] = constraints.get("signals", {}) or {}
        normalized["current_weights"] = {
            symbol.upper(): float(weight)
            for symbol, weight in (constraints.get("current_weights", {}) or {}).items()
        }
        normalized["per_asset"] = {
            symbol.upper(): {
                "min_weight": float(item.get("min_weight", normalized["min_weight_per_asset"])),
                "max_weight": float(item.get("max_weight", normalized["max_weight_per_asset"])),
            }
            for symbol, item in (constraints.get("per_asset", {}) or {}).items()
        }

        risk_tolerance = float(normalized.get("risk_tolerance", 0.5))
        normalized["risk_tolerance"] = min(max(risk_tolerance, 0.0), 1.0)

        return normalized

    def zscore_normalize(self, signal: dict[str, float] | pd.Series | np.ndarray, symbols: list[str]) -> np.ndarray:
        if isinstance(signal, np.ndarray):
            values = signal.astype(float)
        else:
            series = pd.Series(signal, dtype=float)
            series.index = [str(idx).upper() for idx in series.index]
            values = series.reindex(symbols).fillna(0.0).to_numpy(dtype=float)

        std = float(np.nanstd(values))
        if std <= 1e-12:
            return np.zeros(len(symbols), dtype=float)

        z = (values - float(np.nanmean(values))) / std
        return np.clip(np.nan_to_num(z, nan=0.0), -3.0, 3.0)

    def compute_technical_signal(self, returns_df: pd.DataFrame, lookback: int = 20) -> dict[str, float]:
        if len(returns_df) < lookback:
            lookback = max(1, len(returns_df))

        window = returns_df.tail(lookback)
        momentum = (1 + window.fillna(0.0)).prod() - 1
        return momentum.to_dict()

    def combine_signals(
        self,
        symbols: list[str],
        technical_signal: dict[str, float],
        sentiment_signal: dict[str, float] | None = None,
        prediction_signal: dict[str, float] | None = None,
    ) -> np.ndarray:
        tech_z = self.zscore_normalize(technical_signal, symbols)
        has_sentiment = bool(sentiment_signal)
        has_prediction = bool(prediction_signal)

        if has_sentiment:
            sentiment_z = self.zscore_normalize(sentiment_signal or {}, symbols)
        else:
            sentiment_z = np.zeros(len(symbols), dtype=float)

        if has_prediction:
            prediction_z = self.zscore_normalize(prediction_signal or {}, symbols)
        else:
            prediction_z = np.zeros(len(symbols), dtype=float)

        # full pipeline weights are the winner of the notebook 03 grid search
        # on training 2020-2021: tech=0.35, sent=0.60, pred=0.05.
        if has_sentiment and has_prediction:
            return 0.35 * tech_z + 0.60 * sentiment_z + 0.05 * prediction_z
        if has_sentiment:
            return 0.67 * tech_z + 0.33 * sentiment_z
        if has_prediction:
            return 0.5 * tech_z + 0.5 * prediction_z
        return tech_z

    def estimate_covariance(self, returns_df: pd.DataFrame) -> np.ndarray:
        clean = returns_df.dropna()
        if len(clean) < 60:
            variances = returns_df.var(skipna=True).fillna(0.0).to_numpy(dtype=float)
            return np.diag(np.maximum(variances, 1e-8))

        model = LedoitWolf()
        model.fit(clean.to_numpy(dtype=float))
        return model.covariance_

    def _weight_bounds(self, symbols: list[str], constraints: dict) -> list[tuple[float, float]]:
        bounds = []
        for symbol in symbols:
            config = constraints["per_asset"].get(symbol.upper(), {})
            min_weight = float(config.get("min_weight", constraints["min_weight_per_asset"]))
            max_weight = float(config.get("max_weight", constraints["max_weight_per_asset"]))
            bounds.append((max(0.0, min_weight), min(1.0, max_weight)))
        return bounds

    def _quick_repair(self, weights: np.ndarray, bounds: list[tuple[float, float]], max_assets: int) -> np.ndarray:
        repaired = np.array(weights, dtype=float).copy()
        repaired = np.clip(repaired, 0.0, None)

        if repaired.sum() <= 0:
            repaired = np.ones(len(repaired), dtype=float)

        repaired = repaired / repaired.sum()
        min_bounds = np.array([lower for lower, _ in bounds], dtype=float)
        max_bounds = np.array([upper for _, upper in bounds], dtype=float)
        repaired = np.minimum(repaired, max_bounds)

        if np.count_nonzero(repaired > 1e-8) > max_assets:
            keep = np.argsort(repaired)[-max_assets:]
            mask = np.zeros(len(repaired), dtype=bool)
            mask[keep] = True
            repaired = repaired * mask

        repaired = np.where((repaired > 1e-8) & (repaired < min_bounds), min_bounds, repaired)
        repaired = np.minimum(repaired, max_bounds)

        total = repaired.sum()
        if total <= 0:
            repaired = np.ones(len(repaired), dtype=float) / len(repaired)
        else:
            repaired /= total

        repaired = np.minimum(repaired, max_bounds)
        repaired /= repaired.sum()
        return repaired

    def _sector_indices(self, symbols: list[str]) -> dict[str, list[int]]:
        sector_indices: dict[str, list[int]] = {}
        for index, symbol in enumerate(symbols):
            sector = self.ticker_to_sector.get(symbol.upper(), "Unknown")
            sector_indices.setdefault(sector, []).append(index)
        return sector_indices

    def csp_repair(
        self,
        proposed_weights: np.ndarray,
        symbols: list[str],
        current_weights: np.ndarray | None = None,
        constraints: dict | None = None,
    ) -> tuple[np.ndarray, dict]:
        config = self._normalize_constraints(constraints)
        bounds = self._weight_bounds(symbols, config)
        sector_indices = self._sector_indices(symbols)
        model = cp_model.CpModel()

        weight_vars = []
        active_vars = []
        min_bounds = []
        max_bounds = []

        for index, (min_weight, max_weight) in enumerate(bounds):
            min_int = int(round(min_weight * SCALE))
            max_int = int(round(max_weight * SCALE))
            var = model.NewIntVar(0, max_int, f"w_{index}")
            active = model.NewBoolVar(f"active_{index}")
            model.Add(var <= max_int * active)
            if min_int > 0:
                model.Add(var >= min_int).OnlyEnforceIf(active)
            model.Add(var == 0).OnlyEnforceIf(active.Not())
            weight_vars.append(var)
            active_vars.append(active)
            min_bounds.append(min_int)
            max_bounds.append(max_int)

        model.Add(sum(weight_vars) == SCALE)
        model.Add(sum(active_vars) <= int(config["max_assets"]))

        sector_cap = int(round(float(config["max_weight_per_sector"]) * SCALE))
        for sector, indices in sector_indices.items():
            if sector != "Unknown":
                model.Add(sum(weight_vars[index] for index in indices) <= sector_cap)

        if current_weights is not None:
            current_scaled = [int(round(float(weight) * SCALE)) for weight in current_weights]
            turnover_terms = []
            for index, current in enumerate(current_scaled):
                delta = model.NewIntVar(0, SCALE, f"delta_{index}")
                model.AddAbsEquality(delta, weight_vars[index] - current)
                turnover_terms.append(delta)
            # Notebook 03 defines turnover as total absolute weight change:
            # sum(abs(w_new - w_old)). Keep the runtime convention identical.
            # current weights are rounded to the integer grid here, so the error
            # is reserved: the limit has to hold for the original weights.
            rounding_error = sum(
                abs(float(weight) * SCALE - scaled)
                for weight, scaled in zip(current_weights, current_scaled)
            )
            max_turnover = max(
                0, math.floor(float(config["max_turnover"]) * SCALE - rounding_error + 1e-6)
            )
            model.Add(sum(turnover_terms) <= max_turnover)

        objective_terms = []
        for index, proposed in enumerate(proposed_weights):
            target = int(round(float(proposed) * SCALE))
            delta = model.NewIntVar(0, SCALE, f"objective_delta_{index}")
            model.AddAbsEquality(delta, weight_vars[index] - target)
            objective_terms.append(delta)

        model.Minimize(sum(objective_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 2.0
        # parallel workers return whichever optimal solution is found first, so
        # the same seed could give different weights. one worker is reproducible
        # unless the time limit above interrupts the search.
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = self.random_seed
        start = time.perf_counter()
        status = solver.Solve(model)
        elapsed_ms = int((time.perf_counter() - start) * 1000)

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            repaired = self._quick_repair(proposed_weights, bounds, int(config["max_assets"]))
            return repaired, {
                "status": "fallback_quick_repair",
                "solve_time_ms": elapsed_ms,
                "n_held": int(np.count_nonzero(repaired > 1e-6)),
                "objective": None,
            }

        repaired = np.array([solver.Value(var) / SCALE for var in weight_vars], dtype=float)
        meta = {
            "status": "optimal" if status == cp_model.OPTIMAL else "feasible",
            "solve_time_ms": elapsed_ms,
            "n_held": int(sum(solver.Value(var) for var in active_vars)),
            "objective": solver.ObjectiveValue(),
        }
        return repaired, meta

    def validate_constraints(
        self,
        weights: np.ndarray,
        symbols: list[str],
        current_weights: np.ndarray | None = None,
        constraints: dict | None = None,
    ) -> tuple[bool, list[str]]:
        config = self._normalize_constraints(constraints)
        bounds = self._weight_bounds(symbols, config)
        sector_indices = self._sector_indices(symbols)
        tolerance = 1e-4
        violations: list[str] = []

        total = float(np.sum(weights))
        if abs(total - 1.0) > tolerance:
            violations.append(f"budget_sum={total:.6f}")

        active_count = int(np.count_nonzero(weights > tolerance))
        if active_count > int(config["max_assets"]):
            violations.append(f"cardinality={active_count}>{int(config['max_assets'])}")

        for index, (symbol, weight) in enumerate(zip(symbols, weights)):
            min_weight, max_weight = bounds[index]
            if weight > max_weight + tolerance:
                violations.append(f"{symbol}.max_weight={weight:.6f}>{max_weight:.6f}")
            if weight > tolerance and weight < min_weight - tolerance:
                violations.append(f"{symbol}.min_weight={weight:.6f}<{min_weight:.6f}")

        sector_cap = float(config["max_weight_per_sector"])
        for sector, indices in sector_indices.items():
            if sector == "Unknown":
                continue
            sector_weight = float(np.sum(weights[indices]))
            if sector_weight > sector_cap + tolerance:
                violations.append(f"{sector}.sector_weight={sector_weight:.6f}>{sector_cap:.6f}")

        if current_weights is not None:
            turnover = float(np.abs(weights - current_weights).sum())
            max_turnover = float(config["max_turnover"])
            if turnover > max_turnover + tolerance:
                violations.append(f"turnover={turnover:.6f}>{max_turnover:.6f}")

        return not violations, violations

    def _objective_score(
        self,
        weights: np.ndarray,
        mu: np.ndarray,
        cov: np.ndarray,
        signals: np.ndarray,
        risk_free_rate: float,
        objective: str,
        current_weights: np.ndarray | None,
        risk_tolerance: float,
    ) -> float:
        portfolio_return = float(np.dot(weights, mu) * 252.0)
        portfolio_vol = float(np.sqrt(np.maximum(weights @ cov @ weights, 1e-12)) * np.sqrt(252.0))
        signal_bonus = float(np.dot(weights, signals))
        concentration_penalty = float(np.sum(np.square(weights)))
        turnover_penalty = 0.0
        if current_weights is not None:
            turnover_penalty = float(np.abs(weights - current_weights).sum() / 2.0)

        if objective == "max_return":
            score = portfolio_return
        elif objective == "min_variance":
            score = -portfolio_vol
        else:
            score = (portfolio_return - risk_free_rate) / max(portfolio_vol, 1e-8)

        risk_penalty = (1.0 - risk_tolerance) * portfolio_vol
        return score + 0.15 * signal_bonus - 0.05 * concentration_penalty - 0.08 * turnover_penalty - risk_penalty

    def signal_risk_score(
        self,
        weights: np.ndarray,
        mu: np.ndarray,
        cov: np.ndarray,
        signals: np.ndarray,
        risk_free_rate: float,
        objective: str = "sharpe",
        current_weights: np.ndarray | None = None,
        risk_tolerance: float = 0.5,
    ) -> float:
        return self._objective_score(
            weights=weights,
            mu=mu,
            cov=cov,
            signals=signals,
            risk_free_rate=risk_free_rate,
            objective=objective,
            current_weights=current_weights,
            risk_tolerance=risk_tolerance,
        )

    def _init_population(
        self,
        n_assets: int,
        population_size: int,
        bounds: list[tuple[float, float]],
        max_assets: int,
        rng: np.random.Generator,
    ) -> np.ndarray:
        population = []
        population.append(np.ones(n_assets, dtype=float) / n_assets)

        for _ in range(max(1, population_size - 1)):
            weights = rng.dirichlet(np.ones(n_assets))
            population.append(self._quick_repair(weights, bounds, max_assets=max_assets))

        return np.vstack(population)

    def _tournament_select(self, population: np.ndarray, scores: np.ndarray, rng: np.random.Generator, k: int = 3) -> np.ndarray:
        indices = rng.choice(len(population), size=min(k, len(population)), replace=False)
        winner = indices[np.argmax(scores[indices])]
        return population[winner].copy()

    def _blx_alpha_crossover(self, parent_a: np.ndarray, parent_b: np.ndarray, rng: np.random.Generator, alpha: float = 0.3) -> np.ndarray:
        lower = np.minimum(parent_a, parent_b)
        upper = np.maximum(parent_a, parent_b)
        interval = upper - lower
        child = rng.uniform(lower - alpha * interval, upper + alpha * interval)
        return np.clip(child, 0.0, None)

    def _gaussian_mutation(self, weights: np.ndarray, generation: int, max_generations: int, rng: np.random.Generator) -> np.ndarray:
        sigma = max(0.005, 0.08 * (1.0 - generation / max(max_generations, 1)))
        mutated = weights + rng.normal(0.0, sigma, size=len(weights))
        return np.clip(mutated, 0.0, None)

    def run_ga(
        self,
        mu: np.ndarray,
        cov: np.ndarray,
        signals: np.ndarray,
        symbols: list[str],
        risk_free_rate: float = 0.02,
        objective: str = "sharpe",
        current_weights: np.ndarray | None = None,
        constraints: dict | None = None,
    ) -> tuple[np.ndarray, dict]:
        config = self._normalize_constraints(constraints)
        bounds = self._weight_bounds(symbols, config)
        max_assets = int(config["max_assets"])
        rng = np.random.default_rng(self.random_seed)
        population = self._init_population(
            len(symbols),
            self.population_size,
            bounds,
            max_assets=max_assets,
            rng=rng,
        )

        best_weights = population[0].copy()
        best_score = float("-inf")
        generations_without_improvement = 0
        elite_count = max(2, int(self.population_size * 0.05))
        generations_run = 0

        for generation in range(self.generations):
            scores = np.array(
                [
                    self.signal_risk_score(
                        weights=weights,
                        mu=mu,
                        cov=cov,
                        signals=signals,
                        risk_free_rate=risk_free_rate,
                        objective=objective,
                        current_weights=current_weights,
                        risk_tolerance=float(config["risk_tolerance"]),
                    )
                    for weights in population
                ],
                dtype=float,
            )

            elite_indices = np.argsort(scores)[-elite_count:]
            elites = population[elite_indices]
            generation_best = float(scores[elite_indices[-1]])

            if generation_best > best_score + 1e-8:
                best_score = generation_best
                best_weights = elites[-1].copy()
                generations_without_improvement = 0
            else:
                generations_without_improvement += 1

            generations_run = generation + 1
            if generations_without_improvement >= self.patience:
                break

            next_population = [elite.copy() for elite in elites]
            while len(next_population) < self.population_size:
                parent_a = self._tournament_select(population, scores, rng)
                parent_b = self._tournament_select(population, scores, rng)
                child = self._blx_alpha_crossover(parent_a, parent_b, rng)
                child = self._gaussian_mutation(child, generation, self.generations, rng)
                child = self._quick_repair(child, bounds, max_assets=max_assets)
                next_population.append(child)

            population = np.vstack(next_population[: self.population_size])

        repaired, csp_meta = self.csp_repair(
            proposed_weights=best_weights,
            symbols=symbols,
            current_weights=current_weights,
            constraints=config,
        )

        final_score = self.signal_risk_score(
            weights=repaired,
            mu=mu,
            cov=cov,
            signals=signals,
            risk_free_rate=risk_free_rate,
            objective=objective,
            current_weights=current_weights,
            risk_tolerance=float(config["risk_tolerance"]),
        )

        meta = {
            "generations_run": generations_run,
            "best_ga_score": best_score,
            "final_score_after_csp": final_score,
            "score_delta_from_csp": final_score - best_score,
            "converged_early": generations_run < self.generations,
            "csp": csp_meta,
        }
        return repaired, meta

    def optimize(
        self,
        returns,
        symbols: list[str],
        risk_free_rate: float = 0.02,
        objective: str = "sharpe",
        constraints: dict | list[dict] | None = None,
    ) -> dict:
        symbols = [symbol.upper() for symbol in symbols]
        returns_df = self._coerce_returns(returns, symbols)
        config = self._normalize_constraints(constraints)
        current_weights_map = config.get("current_weights", {})
        current_weights = np.array([float(current_weights_map.get(symbol, 0.0)) for symbol in symbols], dtype=float)
        if current_weights.sum() > 0:
            current_weights = current_weights / current_weights.sum()
        else:
            current_weights = None

        technical_signal = self.compute_technical_signal(returns_df)
        sentiment_signal = {
            symbol.upper(): float(value)
            for symbol, value in (config["signals"].get("sentiment", {}) or {}).items()
        }
        prediction_signal = {
            symbol.upper(): float(value)
            for symbol, value in (config["signals"].get("prediction", {}) or {}).items()
        }
        combined_signal = self.combine_signals(
            symbols=symbols,
            technical_signal=technical_signal,
            sentiment_signal=sentiment_signal,
            prediction_signal=prediction_signal,
        )

        historical_mean = returns_df.mean(skipna=True).reindex(symbols).fillna(0.0).to_numpy(dtype=float)
        historical_std = returns_df.std(skipna=True).reindex(symbols).fillna(0.0).to_numpy(dtype=float)
        mu = historical_mean + 0.5 * historical_std * combined_signal
        cov = self.estimate_covariance(returns_df.reindex(columns=symbols))

        optimal_weights, ga_meta = self.run_ga(
            mu=mu,
            cov=cov,
            signals=combined_signal,
            symbols=symbols,
            risk_free_rate=risk_free_rate,
            objective=objective,
            current_weights=current_weights,
            constraints=config,
        )

        constraint_check_passed, constraint_violations = self.validate_constraints(
            weights=optimal_weights,
            symbols=symbols,
            current_weights=current_weights,
            constraints=config,
        )
        solver_status = str(ga_meta["csp"]["status"])

        # use raw historical mean for display metrics (not signal-boosted mu)
        # so "expected return" reflects actual historical performance, not z-score signals
        expected_annual_return = float(np.dot(optimal_weights, historical_mean) * 252.0)
        expected_annual_volatility = float(np.sqrt(np.maximum(optimal_weights @ cov @ optimal_weights, 1e-12)) * np.sqrt(252.0))
        sharpe_ratio = float((expected_annual_return - risk_free_rate) / max(expected_annual_volatility, 1e-8))

        current_sharpe = None
        if current_weights is not None and current_weights.sum() > 0:
            current_return = float(np.dot(current_weights, historical_mean) * 252.0)
            current_vol = float(np.sqrt(np.maximum(current_weights @ cov @ current_weights, 1e-12)) * np.sqrt(252.0))
            current_sharpe = float((current_return - risk_free_rate) / max(current_vol, 1e-8))

        return {
            "weights": {symbol: float(weight) for symbol, weight in zip(symbols, optimal_weights)},
            "expected_annual_return": expected_annual_return,
            "expected_annual_volatility": expected_annual_volatility,
            "sharpe_ratio": sharpe_ratio,
            "current_sharpe_ratio": current_sharpe,
            "solver_time_ms": ga_meta["csp"]["solve_time_ms"],
            "all_constraints_satisfied": (
                solver_status in {"optimal", "feasible"} and constraint_check_passed
            ),
            "solver_status": solver_status,
            "constraint_check_passed": constraint_check_passed,
            "constraint_violations": constraint_violations,
            "ga_meta": ga_meta,
            "signals": {
                "technical": {symbol: float(technical_signal.get(symbol, 0.0)) for symbol in symbols},
                "sentiment": {symbol: float(sentiment_signal.get(symbol, 0.0)) for symbol in symbols},
                "prediction": {symbol: float(prediction_signal.get(symbol, 0.0)) for symbol in symbols},
                "combined": {symbol: float(value) for symbol, value in zip(symbols, combined_signal)},
            },
            "constraints": {
                "max_weight_per_asset": float(config["max_weight_per_asset"]),
                "min_weight_per_asset": float(config["min_weight_per_asset"]),
                "max_weight_per_sector": float(config["max_weight_per_sector"]),
                "max_assets": int(config["max_assets"]),
                "max_turnover": float(config["max_turnover"]),
                "risk_tolerance": float(config["risk_tolerance"]),
                "per_asset": config["per_asset"],
            },
        }
