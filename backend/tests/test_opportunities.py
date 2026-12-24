"""Opportunity scout: scoring rules, shortlist, model review and the scoped questions."""
from __future__ import annotations

import pytest

from app.models.opportunity import OpportunityDecision as Decision
from app.models.opportunity import OpportunityQuestion, RiskProfile
from app.services.opportunity.features import TickerFeatures
from app.services.opportunity.reviewer import OpportunityLLMReviewer
from app.services.opportunity.scoring import PROFILE_REGISTRY, OpportunityCandidate, OpportunityScorer
from tests.helpers import StubLanguageModel

API = "/api/v1/opportunities"
SYMBOLS = ("JNJ", "KO", "PEP")


def features(symbol: str = "AAA", **overrides) -> TickerFeatures:
    """A ticker that every risk profile labels as a buy candidate."""
    values = {
        "sector": "Healthcare",
        "return_5d": 0.05,
        "return_20d": 0.20,
        "return_60d": 0.35,
        "rsi_14": 60.0,
        "macd_histogram": 0.5,
        "volatility_annualized": 0.15,
        "max_drawdown": -0.05,
        "sharpe_annualized": 1.5,
        "beta": 0.9,
        "predicted_return_5d": 0.04,
        "prediction_confidence": 0.9,
        "sentiment_score": 0.5,
        "pe_ratio": 9.0,
        "eps": 4.0,
        "headlines": [{"sentiment_score": 0.5}],
        "news_count": 1,
        "freshness_days": 1,
    }
    return TickerFeatures(symbol=symbol, **{**values, **overrides})


def scorer(profile: RiskProfile = RiskProfile.MODERATE, **signals) -> OpportunityScorer:
    switches = dict.fromkeys(("use_sentiment", "use_prediction", "use_fundamentals", "use_news"), True)
    return OpportunityScorer(profile, **{**switches, **signals})


def score(profile: RiskProfile = RiskProfile.MODERATE, **overrides) -> OpportunityCandidate:
    [candidate] = scorer(profile).score_universe([features(**overrides)])
    return candidate


# ---------------------------------------------------------------------------
# scoring
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("profile", list(RiskProfile))
def test_profile_weights_add_up_to_one(profile):
    assert PROFILE_REGISTRY[profile].total() == pytest.approx(1.0)
    assert score(profile).decision == Decision.BUY_CANDIDATE


@pytest.mark.parametrize(
    ("overrides", "decision"),
    [
        ({"max_drawdown": -0.55}, Decision.AVOID),
        ({"beta": 2.9}, Decision.AVOID),
        ({"max_drawdown": -0.45}, Decision.WATCH),
        ({"predicted_return_5d": -0.001}, Decision.WATCH),
        ({"rsi_14": 80.0, "predicted_return_5d": None}, Decision.WATCH),
        ({"sharpe_annualized": -0.1, "max_drawdown": -0.41}, Decision.WATCH),
    ],
    ids=["extreme drawdown", "extreme beta", "severe drawdown", "negative forecast", "overbought", "negative sharpe"],
)
def test_guardrails_override_a_high_score(overrides, decision):
    candidate = score(**overrides)

    assert candidate.opportunity_score >= PROFILE_REGISTRY[RiskProfile.MODERATE].buy_score_min
    assert candidate.decision == decision


def test_stale_prices_are_penalised_up_to_a_limit():
    limit = PROFILE_REGISTRY[RiskProfile.MODERATE].freshness_max_days

    assert score(freshness_days=limit).freshness_penalty == 0
    assert score(freshness_days=limit + 5).freshness_penalty == pytest.approx(0.10)
    assert score(freshness_days=1000).freshness_penalty == pytest.approx(0.30)


def test_disabled_signals_do_not_count():
    muted = scorer(use_sentiment=False, use_prediction=False, use_fundamentals=False, use_news=False)

    [candidate] = muted.score_universe([features()])

    assert candidate.signals_used == ["technical", "risk"]
    assert (candidate.sentiment, candidate.prediction, candidate.fundamental, candidate.news) == (0, 0, 0, 0)


def test_ranking_and_shortlist():
    universe = [
        features("WEAK", predicted_return_5d=-0.01),
        features("BEST"),
        features("RISKY", max_drawdown=-0.60),
        features("NOHISTORY", dropped=True),
        features("GOOD", return_20d=0.05),
    ]

    ranked = scorer().score_universe(universe)
    shortlist = scorer().pick_shortlist(ranked)

    assert "NOHISTORY" not in [candidate.features.symbol for candidate in ranked]
    scores = [candidate.opportunity_score for candidate in ranked]
    assert scores == sorted(scores, reverse=True)
    # buys first, then watches up to three names; an avoid is never used as filler
    assert [(c.features.symbol, c.decision) for c in shortlist] == [
        ("BEST", Decision.BUY_CANDIDATE),
        ("GOOD", Decision.BUY_CANDIDATE),
        ("WEAK", Decision.WATCH),
    ]


def test_shortlist_is_capped():
    ranked = scorer().score_universe([features(f"T{number}") for number in range(15)])

    assert len(scorer().pick_shortlist(ranked)) == 10


# ---------------------------------------------------------------------------
# model review
# ---------------------------------------------------------------------------


def review(reply):
    return OpportunityLLMReviewer(StubLanguageModel(structured=reply)).review_shortlist(
        risk_profile_label="Moderate",
        active_signals=["technical", "risk"],
        candidates=scorer().score_universe([features("AAA"), features("BBB")]),
        run_headline="",
    )


def test_review_adds_prose_and_nothing_else():
    reply = {
        "summary": " Two defensive names. ",
        "items": [
            {"ticker": "aaa", "headline": "Steady growth", "drivers": ["invented"], "risks": ["invented"]},
            {"ticker": "ZZZ", "headline": "Unknown ticker"},
        ],
    }

    reviewed, fallback = review(reply), review(None)

    assert set(reviewed.items_by_symbol) == {"AAA", "BBB"}
    assert reviewed.items_by_symbol["AAA"].headline == "Steady growth"
    assert reviewed.items_by_symbol["AAA"].drivers == fallback.items_by_symbol["AAA"].drivers
    assert reviewed.items_by_symbol["AAA"].risks == fallback.items_by_symbol["AAA"].risks
    assert reviewed.items_by_symbol["BBB"] == fallback.items_by_symbol["BBB"]
    assert (reviewed.summary, reviewed.llm_status) == ("Two defensive names.", "ok")


@pytest.mark.parametrize(
    "reply",
    [
        {},
        {"items": "none", "summary": 3},
        {"items": [None, "AAA", {"ticker": ["AAA"]}, {"ticker": "AAA", "headline": {"text": "x"}}]},
    ],
    ids=str,
)
def test_malformed_review_keeps_the_computed_reasons(reply):
    reviewed, fallback = review(reply), review(None)

    assert reviewed.summary is None
    for symbol, reasoning in fallback.items_by_symbol.items():
        assert reviewed.items_by_symbol[symbol].headline is None
        assert reviewed.items_by_symbol[symbol].drivers == reasoning.drivers
    assert fallback.llm_status == "unavailable"


# ---------------------------------------------------------------------------
# api
# ---------------------------------------------------------------------------


def run_scout(client, account, **overrides) -> dict:
    body = {"universe_kind": "MANUAL", "tickers": list(SYMBOLS), "use_prediction": False, **overrides}
    response = client.post(f"{API}/scout", json=body, headers=account.headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_scout_run_is_ranked_and_stored(client, alice, seed_prices):
    seed_prices(*SYMBOLS)

    run = run_scout(client, alice, tickers=["jnj", "KO", "ko ", "PEP", "NOPE"])

    summary = run["summary"]
    assert (summary["universe_size"], summary["evaluated_count"], summary["excluded_count"]) == (4, 3, 1)
    assert summary["llm_status"] == "unavailable"
    assert summary["shortlist_count"] == len(run["opportunities"]) > 0
    assert [item["rank"] for item in run["opportunities"]] == list(range(1, len(run["opportunities"]) + 1))
    for item in run["opportunities"]:
        assert item["scores"]["prediction"] == 0
        assert item["reasoning"]["headline"] is None
        assert item["snapshot"]["freshness_days"] <= 3
    stored = client.get(f"{API}/scout/{run['id']}", headers=alice.headers).json()
    assert stored == run
    assert client.get(f"{API}/scout", headers=alice.headers).json() == [run]


def test_missing_review_lowers_confidence_by_a_fixed_amount(client, alice, seed_prices, stub_model):
    seed_prices(*SYMBOLS)
    stub_model.structured = {"items": []}
    reviewed = run_scout(client, alice)
    stub_model.available = False
    unreviewed = run_scout(client, alice)

    assert (reviewed["summary"]["llm_status"], unreviewed["summary"]["llm_status"]) == ("ok", "unavailable")
    for with_review, without in zip(reviewed["opportunities"], unreviewed["opportunities"], strict=True):
        assert without["opportunity_score"] == with_review["opportunity_score"]
        assert without["confidence"] == pytest.approx(with_review["confidence"] - 0.10)


def test_question_is_answered_from_the_stored_run(client, alice, seed_prices, stub_model):
    seed_prices(*SYMBOLS)
    run = run_scout(client, alice)
    first, *others = run["opportunities"]
    stub_model.text = "  It has the strongest momentum. "

    url = f"{API}/{first['id']}/questions"
    answer = client.post(url, json={"question": "Why is it first?"}, headers=alice.headers).json()

    assert answer["answer"] == "It has the strongest momentum."
    prompt = stub_model.text_calls[0]["prompt"]
    assert "Why is it first?" in prompt
    assert all(item["symbol"] in prompt for item in [first, *others])
    assert client.get(url, headers=alice.headers).json() == [answer]


@pytest.mark.parametrize(("available", "text"), [(False, "unused"), (True, None), (True, "  ")])
def test_unanswered_question_is_not_stored(client, db, alice, seed_prices, stub_model, available, text):
    seed_prices(*SYMBOLS)
    run = run_scout(client, alice)
    stub_model.available, stub_model.text = available, text

    url = f"{API}/{run['opportunities'][0]['id']}/questions"
    response = client.post(url, json={"question": "Why is it first?"}, headers=alice.headers)

    assert response.status_code == 503
    assert db.query(OpportunityQuestion).count() == 0


@pytest.mark.parametrize(
    "body",
    [
        {"universe_kind": "SECTOR"},
        {"universe_kind": "PORTFOLIO"},
        {"universe_kind": "MANUAL", "tickers": [" "]},
        {"universe_kind": "MANUAL", "tickers": [f"T{number}" for number in range(41)]},
    ],
    ids=["no sector", "no portfolio", "no tickers", "too many tickers"],
)
def test_incomplete_universe_is_rejected(client, alice, body):
    assert client.post(f"{API}/scout", json=body, headers=alice.headers).status_code == 422


def test_unknown_sector_is_a_bad_request(client, alice):
    body = {"universe_kind": "SECTOR", "sector": "Alchemy"}

    assert client.post(f"{API}/scout", json=body, headers=alice.headers).status_code == 400
