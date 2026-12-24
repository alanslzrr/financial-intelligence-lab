"""Constraint handling and reproducibility of the GA + CP-SAT optimiser."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.ml.portfolio_optimizer import DEFAULT_CONSTRAINTS, PortfolioOptimizer
from app.schemas.rebalancing import ConstraintsConfig

SECTORS = ["Tech", "Health", "Energy", "Finance"]
SYMBOLS = [f"{sector[0]}{n}" for sector in SECTORS for n in range(1, 4)]
SECTOR_OF = {f"{sector[0]}{n}": sector for sector in SECTORS for n in range(1, 4)}
TOLERANCE = 1e-4


@pytest.fixture
def optimizer() -> PortfolioOptimizer:
    instance = PortfolioOptimizer()
    instance.ticker_to_sector = dict(SECTOR_OF)
    return instance


@pytest.fixture
def returns() -> pd.DataFrame:
    rng = np.random.default_rng(3)
    drift = np.linspace(-0.0005, 0.0015, len(SYMBOLS))
    market = rng.normal(0.0, 0.008, size=(300, 1))
    return pd.DataFrame(market + rng.normal(drift, 0.010, size=(300, len(SYMBOLS))), columns=SYMBOLS)


def assert_feasible(weights: dict[str, float], *, min_weight=0.03, max_weight=0.25, sector_cap=0.40, max_assets=20):
    values = np.array(list(weights.values()))
    assert values.sum() == pytest.approx(1.0, abs=TOLERANCE)
    held = values[values > TOLERANCE]
    assert len(held) <= max_assets
    assert held.min() >= min_weight - TOLERANCE
    assert held.max() <= max_weight + TOLERANCE
    for sector in SECTORS:
        exposure = sum(weight for symbol, weight in weights.items() if SECTOR_OF[symbol] == sector)
        assert exposure <= sector_cap + TOLERANCE


@pytest.mark.parametrize("objective", ["sharpe", "min_variance", "max_return"])
def test_default_constraints_hold_for_every_objective(optimizer, returns, objective):
    result = optimizer.optimize(returns, SYMBOLS, objective=objective)

    assert_feasible(result["weights"])
    assert result["solver_status"] == "optimal"
    assert result["all_constraints_satisfied"] is True
    assert result["constraint_violations"] == []


def test_cardinality_limits_the_number_of_holdings(optimizer, returns):
    result = optimizer.optimize(returns, SYMBOLS, constraints={"max_assets": 5})

    assert_feasible(result["weights"], max_assets=5)
    assert result["ga_meta"]["csp"]["n_held"] <= 5


def test_custom_bounds_and_sector_cap_are_applied(optimizer, returns):
    limits = {"min_weight_per_asset": 0.05, "max_weight_per_asset": 0.15, "max_weight_per_sector": 0.30}

    result = optimizer.optimize(returns, SYMBOLS, constraints=limits)

    assert_feasible(result["weights"], min_weight=0.05, max_weight=0.15, sector_cap=0.30)
    assert result["all_constraints_satisfied"] is True


def test_per_asset_bounds_override_the_global_ones(optimizer):
    proposal = np.zeros(len(SYMBOLS))
    proposal[[0, 3, 6, 9]] = 0.25

    weights, meta = optimizer.csp_repair(
        proposal, SYMBOLS, constraints={"per_asset": {"t1": {"min_weight": 0.10, "max_weight": 0.12}}}
    )

    assert meta["status"] == "optimal"
    assert weights[0] == pytest.approx(0.12)
    assert weights.sum() == pytest.approx(1.0)


def test_turnover_is_the_total_absolute_weight_change(optimizer, returns):
    current = {symbol: 1 / len(SYMBOLS) for symbol in SYMBOLS}

    result = optimizer.optimize(
        returns, SYMBOLS, constraints={"current_weights": current, "max_turnover": 0.20}
    )

    turnover = sum(abs(result["weights"][symbol] - current[symbol]) for symbol in SYMBOLS)
    assert turnover <= 0.20 + 1e-9
    assert result["all_constraints_satisfied"] is True
    assert result["current_sharpe_ratio"] is not None


def test_infeasible_constraints_are_reported_and_not_certified(optimizer, returns):
    # two holdings capped at 25% each cannot add up to 100%
    result = optimizer.optimize(returns, SYMBOLS, constraints={"max_assets": 2})

    assert result["solver_status"] == "fallback_quick_repair"
    assert result["all_constraints_satisfied"] is False
    assert any("max_weight" in violation for violation in result["constraint_violations"])


def test_unreachable_turnover_is_reported_as_a_violation(optimizer, returns):
    # everything in one asset: reaching the 25% cap needs a turnover of 1.5
    result = optimizer.optimize(
        returns, SYMBOLS, constraints={"current_weights": {"T1": 1.0}, "max_turnover": 0.30}
    )

    assert result["solver_status"] == "fallback_quick_repair"
    assert result["constraint_check_passed"] is False
    assert any(violation.startswith("turnover=") for violation in result["constraint_violations"])


def test_repair_keeps_a_feasible_proposal(optimizer):
    proposal = np.zeros(len(SYMBOLS))
    proposal[[0, 3, 6, 9]] = 0.25

    weights, meta = optimizer.csp_repair(proposal, SYMBOLS)

    assert meta["objective"] == 0
    np.testing.assert_allclose(weights, proposal, atol=1e-9)


def test_repair_is_reproducible_when_several_solutions_tie(optimizer):
    # concentrated proposals leave many equally distant ways to place the excess weight
    symbols = optimizer.universe[:20]
    optimizer.ticker_to_sector = PortfolioOptimizer().ticker_to_sector
    for seed in range(6):
        proposal = np.random.default_rng(seed).dirichlet(np.full(len(symbols), 0.3))
        first, _ = optimizer.csp_repair(proposal, symbols)
        for _ in range(3):
            again, _ = optimizer.csp_repair(proposal, symbols)
            np.testing.assert_array_equal(first, again)


def test_same_seed_gives_the_same_portfolio(returns):
    def run() -> dict[str, float]:
        instance = PortfolioOptimizer()
        instance.ticker_to_sector = dict(SECTOR_OF)
        return instance.optimize(returns, SYMBOLS)["weights"]

    first = run()
    assert all(run() == first for _ in range(4))


def test_seed_is_read_from_the_environment(monkeypatch, returns):
    def search(seed: str) -> dict:
        monkeypatch.setenv("OPTIMIZATION_RANDOM_SEED", seed)
        monkeypatch.setenv("OPTIMIZATION_GENERATIONS", "3")
        return PortfolioOptimizer().optimize(returns, SYMBOLS)["ga_meta"]

    assert search("1")["best_ga_score"] == search("1")["best_ga_score"]
    assert search("1")["best_ga_score"] != search("2")["best_ga_score"]


def test_defaults_match_the_api_schema():
    # the module comment asks for both sides to be edited together
    assert DEFAULT_CONSTRAINTS == ConstraintsConfig().model_dump()


@pytest.mark.parametrize(
    ("weights", "expected"),
    [
        ({"T1": 0.25, "H1": 0.25, "E1": 0.25}, "budget_sum"),
        ({"T1": 0.40, "H1": 0.20, "E1": 0.20, "F1": 0.20}, "T1.max_weight"),
        ({"T1": 0.01, "H1": 0.25, "E1": 0.25, "F1": 0.25, "F2": 0.24}, "T1.min_weight"),
        ({"T1": 0.25, "T2": 0.25, "H1": 0.25, "E1": 0.25}, "Tech.sector_weight"),
    ],
)
def test_validation_names_the_broken_constraint(optimizer, weights, expected):
    vector = np.array([weights.get(symbol, 0.0) for symbol in SYMBOLS])

    passed, violations = optimizer.validate_constraints(vector, SYMBOLS)

    assert passed is False
    assert any(violation.startswith(expected) for violation in violations)


def test_covariance_is_diagonal_with_a_short_history(optimizer, returns):
    short = optimizer.estimate_covariance(returns.head(30))
    full = optimizer.estimate_covariance(returns)

    np.testing.assert_allclose(short, np.diag(np.diag(short)))
    assert np.count_nonzero(full - np.diag(np.diag(full))) > 0
    assert np.linalg.eigvalsh(full).min() > 0


def test_signal_normalisation(optimizer):
    symbols = ["A", "B", "C"]

    assert optimizer.zscore_normalize({"A": 1.0, "B": 1.0, "C": 1.0}, symbols).tolist() == [0.0, 0.0, 0.0]
    scores = optimizer.zscore_normalize({"a": 1.0, "b": 2.0, "c": 3.0}, symbols)
    assert scores[1] == pytest.approx(0.0)
    assert scores[0] == pytest.approx(-scores[2])


def test_signal_weights_depend_on_the_available_signals(optimizer):
    symbols = ["A", "B"]
    up, down = {"A": 1.0, "B": -1.0}, {"A": -1.0, "B": 1.0}

    assert optimizer.combine_signals(symbols, up)[0] == pytest.approx(1.0)
    assert optimizer.combine_signals(symbols, up, sentiment_signal=down)[0] == pytest.approx(0.67 - 0.33)
    assert optimizer.combine_signals(symbols, up, prediction_signal=down)[0] == pytest.approx(0.0)
    assert optimizer.combine_signals(symbols, up, down, up)[0] == pytest.approx(0.35 - 0.60 + 0.05)
