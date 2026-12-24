"""Written analyses: prompt data, cache, failures and isolation between users."""
from __future__ import annotations

import pytest

from app.models.analysis import AnalysisRequest, AnalysisStatus

API = "/api/v1/analysis"


def analyse(client, account, symbol: str = "AAPL", **params):
    return client.post(f"{API}/asset/{symbol}", params=params, headers=account.headers)


def test_analysis_describes_the_most_recent_prices(client, alice, seed_prices, stub_model):
    closes = seed_prices("AAPL")["AAPL"]["close"]
    stub_model.text = "Momentum is positive."

    response = analyse(client, alice, "aapl")

    body = response.json()
    assert response.status_code == 200
    assert (body["asset_symbol"], body["analysis_text"]) == ("AAPL", "Momentum is positive.")
    assert body["disclaimer"]
    # the seeded series rises, so reading it backwards would report the opposite
    prompt = stub_model.text_calls[0]["prompt"]
    assert f"Current price: ${closes.iloc[-1]:.2f}" in prompt
    weekly_change = (closes.iloc[-1] / closes.iloc[-6] - 1) * 100
    assert f"Weekly change: {weekly_change:+.2f}%" in prompt
    indicators = body["technical_indicators"]
    assert indicators["trend"] in prompt
    assert float(indicators["sma_20"]) == pytest.approx(closes.tail(20).mean(), abs=1e-3)
    assert float(indicators["sma_50"]) == pytest.approx(closes.tail(50).mean(), abs=1e-3)


def test_analysis_is_cached_per_user(client, alice, bob, seed_prices, stub_model):
    seed_prices("AAPL")
    stub_model.text = "First."
    first = analyse(client, alice).json()

    stub_model.text = "Second."
    assert analyse(client, alice).json() == first
    assert analyse(client, bob).json()["analysis_text"] == "Second."
    assert analyse(client, alice, force_regenerate=True).json()["analysis_text"] == "Second."


def test_cache_can_be_cleared(client, alice, seed_prices, stub_model):
    seed_prices("AAPL")
    stub_model.text = "First."
    analyse(client, alice)

    assert client.delete(f"{API}/cache/asset/AAPL", headers=alice.headers).status_code == 204

    stub_model.text = "Second."
    assert analyse(client, alice).json()["analysis_text"] == "Second."


@pytest.mark.parametrize(("symbol", "text"), [("AAPL", None), ("NOPE", "unused")], ids=["no reply", "no prices"])
def test_failed_analysis_is_recorded(client, db, alice, seed_prices, stub_model, symbol, text):
    seed_prices("AAPL")
    stub_model.text = text

    assert analyse(client, alice, symbol).status_code == 500
    assert db.query(AnalysisRequest).one().status == AnalysisStatus.FAILED
    assert client.get(f"{API}/history", headers=alice.headers).json() == []


def test_analysis_without_a_key_is_an_error(client, alice, seed_prices):
    seed_prices("AAPL")

    assert analyse(client, alice).status_code == 500


def test_portfolio_analysis_and_history(client, alice, bob, make_portfolio, seed_prices, stub_model):
    seed_prices("AAPL")
    portfolio_id = make_portfolio(alice, positions={"AAPL": ("10", "100.00")})
    stub_model.text = "Concentrated in one name."

    created = client.post(f"{API}/portfolio/{portfolio_id}", headers=alice.headers)

    assert created.status_code == 200
    assert "- AAPL:" in stub_model.text_calls[0]["prompt"]
    history = client.get(f"{API}/history", params={"portfolio_id": portfolio_id}, headers=alice.headers)
    assert [item["id"] for item in history.json()] == [created.json()["id"]]
    assert client.get(f"{API}/history", headers=bob.headers).json() == []
