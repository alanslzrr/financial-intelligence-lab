"""
Optimisation, rebalancing and forecasts through the API.

Prices, headline scores and LSTM weights are the files tracked in the
repository. No provider key is set, so nothing is requested from the network.
"""
from __future__ import annotations

import pytest

from app.models.prediction import Prediction
from app.models.rebalancing_recommendation import RebalancingRecommendation
from app.services import ablation_service
from app.services.data_loader import load_cached_price_frame

API = "/api/v1"
# two holdings in Technology, the rest in different sectors
POSITIONS = {symbol: ("10", "100.00") for symbol in ("AAPL", "MSFT", "JPM", "CVX", "KO", "GILD", "DIS", "NEM")}


@pytest.fixture
def portfolio_id(alice, make_portfolio) -> str:
    return make_portfolio(alice, positions=POSITIONS)


def rebalance(client, account, portfolio_id: str, path: str = "", **body) -> dict:
    response = client.post(f"{API}/rebalancing/{portfolio_id}{path}", json=body, headers=account.headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_rebalancing_respects_the_requested_limits(client, db, alice, portfolio_id):
    limits = {
        "max_weight_per_asset": 0.20,
        "min_weight_per_asset": 0.03,
        "max_weight_per_sector": 0.30,
        "max_turnover": 0.25,
        "max_assets": 8,
    }

    result = rebalance(client, alice, portfolio_id, constraints_config=limits)

    targets = {action["symbol"]: action["target_weight"] for action in result["actions"]}
    assert sum(targets.values()) == pytest.approx(1.0, abs=1e-6)
    assert all(weight == 0 or 0.03 - 1e-6 <= weight <= 0.20 + 1e-6 for weight in targets.values())
    assert targets["AAPL"] + targets["MSFT"] <= 0.30 + 1e-6
    assert sum(abs(action["delta"]) for action in result["actions"]) <= 0.25 + 1e-6
    assert result["constraint_violations"] == []
    assert result["all_constraints_satisfied"]
    for action in result["actions"]:
        expected = "hold" if abs(action["delta"]) < 0.005 else "buy" if action["delta"] > 0 else "sell"
        assert action["action"] == expected

    stored = db.query(RebalancingRecommendation).one()
    assert str(stored.portfolio_id) == portfolio_id
    assert stored.recommended_weights == pytest.approx(targets)


def test_rebalancing_is_repeatable(client, alice, portfolio_id):
    assert rebalance(client, alice, portfolio_id) == rebalance(client, alice, portfolio_id)


def test_signals_can_be_switched_off(client, alice, portfolio_id):
    with_signals = rebalance(client, alice, portfolio_id)
    without = rebalance(client, alice, portfolio_id, use_sentiment=False, use_predictions=False)

    assert with_signals["signals_used"] == ["technical", "sentiment", "prediction"]
    assert without["signals_used"] == ["technical"]


def test_portfolio_with_recommendations_can_be_deleted(client, db, alice, portfolio_id):
    rebalance(client, alice, portfolio_id, use_predictions=False)

    assert client.delete(f"{API}/portfolios/{portfolio_id}", headers=alice.headers).status_code == 204
    assert db.query(RebalancingRecommendation).count() == 0


def test_portfolio_without_positions_cannot_be_rebalanced(client, alice, make_portfolio):
    response = client.post(f"{API}/rebalancing/{make_portfolio(alice)}", json={}, headers=alice.headers)

    assert response.status_code == 404
    assert "no positions" in response.json()["detail"]


def test_explanation_without_a_language_model(client, alice, portfolio_id):
    result = rebalance(client, alice, portfolio_id, "/explain")

    assert result["timing"]["llm_status"] == "unavailable"
    assert result["final_report"]["llm_status"] == "unavailable"
    assert {decision["ticker"] for decision in result["timing"]["decisions"]} == set(POSITIONS)
    assert result["final_report"]["recommended_action"] in {"execute", "review", "reject"}
    assert result["final_report"]["portfolio_rationale"]


def test_explanation_survives_malformed_replies(client, alice, portfolio_id, stub_model):
    stub_model.structured = {
        "flags": [{"ticker": "AAPL", "reason": "x", "bias_type": ["overfitting"]}],
        "decisions": [{"ticker": "AAPL", "decision": ["Buy"]}, {"ticker": "MSFT", "decision": "Buy"}],
        "challenges": [{"ticker": "AAPL", "issue": "x", "severity": {"level": "high"}}],
        "sector_risks": [{"text": "x", "severity": []}],
    }
    stub_model.text = "Written rationale."

    result = rebalance(client, alice, portfolio_id, "/explain")

    decisions = {d["ticker"]: d for d in result["timing"]["decisions"]}
    assert decisions["AAPL"]["decision"] == "Hold"
    assert decisions["MSFT"]["llm_decision"] == "Buy"
    assert result["final_report"]["portfolio_rationale"] == "Written rationale."


@pytest.mark.parametrize("objective", ["sharpe", "min_variance", "max_return"])
def test_optimization_returns_a_full_allocation(client, alice, portfolio_id, objective):
    response = client.post(
        f"{API}/prediction/optimization/{portfolio_id}", json={"objective": objective}, headers=alice.headers
    )

    body = response.json()
    assert response.status_code == 200
    assert sum(item["weight"] for item in body["weights"]) == pytest.approx(1.0, abs=1e-6)
    assert body["expected_annual_volatility"] > 0
    assert body["constraint_violations"] == []


def test_forecast_is_returned_and_stored(client, db, alice):
    response = client.post(f"{API}/prediction/aapl", json={"horizon_days": 3}, headers=alice.headers)

    body = response.json()
    assert response.status_code == 200
    assert (body["symbol"], body["horizon_days"], body["source"]) == ("AAPL", 3, "persisted_lstm_model")
    assert body["current_price"] == pytest.approx(load_cached_price_frame("AAPL")["close"].iloc[-1])
    dates = [forecast["date"] for forecast in body["forecasts"]]
    assert dates == sorted(set(dates))
    assert len(dates) == 3
    for forecast in body["forecasts"]:
        assert forecast["confidence_lower"] < forecast["predicted_price"] < forecast["confidence_upper"]
    assert db.query(Prediction).one().horizon_days == 3


def test_expected_return_interval_contains_the_forecast(client, alice):
    body = client.post(f"{API}/prediction/AAPL/return", json={}, headers=alice.headers).json()

    assert body["confidence_lower"] < body["predicted_return_5d"] < body["confidence_upper"]


@pytest.mark.parametrize("path", ["prediction/NOPE", "prediction/NOPE/return", "volatility/NOPE"])
def test_symbol_without_history_is_a_bad_request(client, alice, path):
    assert client.post(f"{API}/{path}", json={}, headers=alice.headers).status_code == 400


def test_volatility_forecast_is_positive(client, alice):
    response = client.post(f"{API}/volatility/AAPL", json={}, headers=alice.headers)

    body = response.json()
    assert response.status_code == 200
    assert 0 < body["predicted_vol_5d"] < 2
    assert body["har_rv_prediction"] > 0


def test_sentiment_uses_the_cached_headline_scores(client, alice):
    body = client.get(f"{API}/sentiment/AAPL", headers=alice.headers).json()

    assert body["data_source"] == "parquet_cache"
    assert body["news_count"] == len(body["items"]) == 10
    average = sum(item["sentiment_score"] for item in body["items"]) / 10
    assert body["overall_score"] == pytest.approx(average, abs=1e-4)


def test_symbol_without_news_is_neutral(client, alice):
    body = client.get(f"{API}/sentiment/NOPE", headers=alice.headers).json()

    assert (body["data_source"], body["overall_score"], body["overall_label"]) == ("empty", 0.0, "neutral")


def test_news_radar_reports_that_the_source_is_unavailable(client, alice, portfolio_id):
    body = client.get(f"{API}/portfolios/{portfolio_id}/news-radar", headers=alice.headers).json()

    assert (body["source_status"], body["degraded"]) == ("unavailable", True)
    assert body["top_alerts"] == []


def test_ablation_results_need_the_exported_files(client, alice, monkeypatch, tmp_path):
    body = client.get(f"{API}/ablation/results", headers=alice.headers).json()
    assert body["variants"]

    monkeypatch.setattr(
        ablation_service.AblationService.__init__,
        "__defaults__",
        (tmp_path / "bootstrap_results.json", tmp_path / "optimization_metrics.json"),
    )
    assert client.get(f"{API}/ablation/results", headers=alice.headers).status_code == 503
