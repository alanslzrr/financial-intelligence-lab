"""
Bias gate, timing, devil's advocate and final report.

Rules decide which tickers can be flagged and which calls are allowed; the
model can only choose inside those limits. Each service is tested with a valid
reply, with malformed ones and with None, which is what the client returns on a
timeout, an API error or invalid JSON.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from app.schemas.decision import BiasGateResult, DevilsAdvocateResult, TimingResult
from app.services.llm.bias_gate import BiasGateService
from app.services.llm.context import DecisionContext, Headline, TechnicalSnapshot, TickerMetrics
from app.services.llm.devils_advocate import DevilsAdvocateService
from app.services.llm.final_report import FinalReportService
from app.services.llm.timing import TimingService
from tests.helpers import StubLanguageModel

# values of the right key but the wrong type, as a model can return them
WRONG_TYPES = [None, 7, True, ["Buy"], {"value": "high"}]


def metrics(sharpe: float = 0.5, max_drawdown: float = -0.10, coverage: float = 1.0) -> TickerMetrics:
    return TickerMetrics(
        sharpe=sharpe,
        max_drawdown=max_drawdown,
        downside_dev=0.01,
        coverage_ratio=coverage,
        first_observation=None,
    )


def technicals(rsi: float) -> TechnicalSnapshot:
    return TechnicalSnapshot(rsi, None, None, None, None, None, None)


def headline(days_old: int) -> Headline:
    published = datetime.now(timezone.utc) - timedelta(days=days_old)
    return Headline("Quarterly results", 0.2, "positive", published)


@pytest.fixture
def ctx() -> DecisionContext:
    """Two holdings that trigger no rule."""
    return DecisionContext(
        portfolio_id="portfolio",
        symbols=["AAA", "BBB"],
        current_weights={"AAA": 0.5, "BBB": 0.5},
        target_weights={"AAA": 0.15, "BBB": 0.15},
        per_ticker_metrics={"AAA": metrics(), "BBB": metrics()},
        sentiment={"AAA": 0.0, "BBB": 0.0},
        prediction={"AAA": 0.0, "BBB": 0.0},
        headlines_by_ticker={},
        technicals_by_ticker={},
        fundamentals_by_ticker={},
        sector_by_ticker={"AAA": "Energy", "BBB": "Technology"},
        sector_exposure={"Energy": 0.15, "Technology": 0.15},
        max_weight_per_sector=0.40,
        max_weight_per_asset=0.25,
        global_sharpe=0.8,
    )


# ---------------------------------------------------------------------------
# bias gate
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ticker_metrics", "news", "expected"),
    [
        (metrics(coverage=0.4), [], ["insufficient_history"]),
        (metrics(sharpe=2.0), [], ["unsupported_signal"]),
        (metrics(sharpe=2.0), [headline(days_old=30)], ["unsupported_signal"]),
        (metrics(sharpe=2.0), [headline(days_old=1)], []),
        (metrics(max_drawdown=-0.45), [], ["downside_risk"]),
        (metrics(), [], []),
    ],
    ids=["short history", "high sharpe", "old news", "recent news", "drawdown", "nothing"],
)
def test_bias_rules(ctx, ticker_metrics, news, expected):
    ctx = replace(
        ctx,
        per_ticker_metrics={**ctx.per_ticker_metrics, "AAA": ticker_metrics},
        headlines_by_ticker={"AAA": news},
    )

    result = BiasGateService(StubLanguageModel(structured=None)).evaluate(ctx)

    assert [flag.bias_type for flag in result.flags] == expected


def test_bias_gate_makes_no_call_without_flags(ctx):
    model = StubLanguageModel(structured={"flags": [{"ticker": "AAA"}]})

    result = BiasGateService(model).evaluate(ctx)

    assert result.flags == []
    assert model.structured_calls == []


@pytest.fixture
def flagged(ctx) -> DecisionContext:
    return replace(ctx, per_ticker_metrics={**ctx.per_ticker_metrics, "AAA": metrics(max_drawdown=-0.45)})


def test_bias_reply_can_only_rewrite_existing_flags(flagged):
    reply = {
        "summary": "One concern.",
        "flags": [
            {"ticker": "aaa", "reason": "Deep drawdown in 2022", "bias_type": "overfitting"},
            {"ticker": "BBB", "reason": "Invented", "bias_type": "lookahead"},
            {"ticker": "ZZZ", "reason": "Unknown", "bias_type": "lookahead"},
        ],
    }

    result = BiasGateService(StubLanguageModel(structured=reply)).evaluate(flagged)

    assert [(f.ticker, f.reason, f.bias_type) for f in result.flags] == [
        ("AAA", "Deep drawdown in 2022", "overfitting")
    ]
    assert (result.summary, result.llm_status) == ("One concern.", "ok")


@pytest.mark.parametrize(
    "reply",
    [
        {},
        {"flags": "none"},
        {"flags": ["AAA", None]},
        {"flags": [{"ticker": "AAA", "reason": "", "bias_type": "overfitting"}]},
        {"flags": [{"ticker": "AAA", "reason": "x", "bias_type": "made_up"}]},
        *({"flags": [{"ticker": "AAA", "reason": "x", "bias_type": value}]} for value in WRONG_TYPES),
    ],
    ids=str,
)
def test_malformed_bias_reply_keeps_the_rule_flag(flagged, reply):
    result = BiasGateService(StubLanguageModel(structured=reply)).evaluate(flagged)

    assert [(f.ticker, f.bias_type) for f in result.flags] == [("AAA", "downside_risk")]


def test_bias_gate_without_a_reply(flagged):
    result = BiasGateService(StubLanguageModel(structured=None)).evaluate(flagged)

    assert [flag.ticker for flag in result.flags] == ["AAA"]
    assert result.llm_status == "unavailable"


# ---------------------------------------------------------------------------
# timing
# ---------------------------------------------------------------------------


def decide(ctx, reply) -> TimingResult:
    return TimingService(StubLanguageModel(structured=reply)).decide(ctx)


def picks(**decisions) -> dict:
    return {
        "decisions": [
            {"ticker": ticker, "decision": decision, "confidence": "High", "justification": "because"}
            for ticker, decision in decisions.items()
        ]
    }


@pytest.mark.parametrize(
    ("changes", "allowed"),
    [
        ({}, ["Buy", "Hold", "Sell", "Avoid"]),
        ({"per_ticker_metrics": {"AAA": metrics(max_drawdown=-0.6)}}, ["Hold", "Sell", "Avoid"]),
        ({"per_ticker_metrics": {"AAA": metrics(sharpe=-0.5)}}, ["Hold", "Sell", "Avoid"]),
        ({"sentiment": {"AAA": -0.5}, "prediction": {"AAA": -0.03}}, ["Hold", "Sell", "Avoid"]),
        ({"sentiment": {"AAA": -0.5}}, ["Buy", "Hold", "Sell", "Avoid"]),
        ({"sentiment": {"AAA": -0.6}}, ["Hold", "Sell", "Avoid"]),
        ({"technicals_by_ticker": {"AAA": technicals(rsi=85)}}, ["Hold", "Sell", "Avoid"]),
        ({"technicals_by_ticker": {"AAA": technicals(rsi=15)}}, ["Buy", "Hold"]),
    ],
    ids=[
        "no rule",
        "drawdown",
        "poor sharpe",
        "negative sentiment and forecast",
        "negative sentiment only",
        "extreme sentiment",
        "overbought",
        "oversold",
    ],
)
def test_guardrails_limit_the_allowed_calls(ctx, changes, allowed):
    result = decide(replace(ctx, symbols=["AAA"], **changes), None)

    assert result.decisions[0].allowed_set == allowed


def test_allowed_pick_is_kept(ctx):
    first, second = decide(ctx, picks(AAA="Buy", BBB="Avoid")).decisions

    assert (first.decision, first.confidence, first.guardrail_triggered) == ("Buy", "High", False)
    assert second.decision == "Avoid"


@pytest.mark.parametrize(("rsi", "pick", "final"), [(85, "Buy", "Hold"), (15, "Sell", "Hold"), (15, "Avoid", "Hold")])
def test_pick_outside_the_allowed_set_is_downgraded(ctx, rsi, pick, final):
    ctx = replace(ctx, symbols=["AAA"], technicals_by_ticker={"AAA": technicals(rsi)})

    [decision] = decide(ctx, picks(AAA=pick)).decisions

    assert (decision.decision, decision.llm_decision) == (final, pick)
    assert decision.guardrail_triggered
    assert decision.guardrail_reasons
    assert decision.confidence == "Low"


@pytest.mark.parametrize(
    "reply",
    [
        {},
        {"decisions": {"AAA": "Buy"}},
        {"decisions": ["Buy"]},
        picks(ZZZ="Buy"),
        *(picks(AAA=value) for value in ["Strong Buy", *WRONG_TYPES]),
    ],
    ids=str,
)
def test_malformed_timing_reply_falls_back_to_hold(ctx, reply):
    decisions = decide(ctx, reply).decisions

    assert [(d.ticker, d.decision, d.confidence) for d in decisions] == [
        ("AAA", "Hold", "Low"),
        ("BBB", "Hold", "Low"),
    ]


@pytest.mark.parametrize("confidence", ["Very high", *WRONG_TYPES])
def test_unknown_confidence_becomes_medium(ctx, confidence):
    reply = picks(AAA="Buy")
    reply["decisions"][0]["confidence"] = confidence

    assert decide(ctx, reply).decisions[0].confidence == "Medium"


def test_timing_without_a_reply(ctx):
    result = decide(ctx, None)

    assert [d.decision for d in result.decisions] == ["Hold", "Hold"]
    assert result.llm_status == "unavailable"


# ---------------------------------------------------------------------------
# devil's advocate
# ---------------------------------------------------------------------------


@pytest.fixture
def challenged(ctx) -> DecisionContext:
    """AAA sits at the asset cap with bad news; Technology is over the sector cap."""
    return replace(
        ctx,
        target_weights={"AAA": 0.25, "BBB": 0.15},
        sentiment={"AAA": -0.40, "BBB": -0.40},
        sector_exposure={"Energy": 0.37, "Technology": 0.45},
    )


def challenge(ctx, reply) -> DevilsAdvocateResult:
    return DevilsAdvocateService(StubLanguageModel(structured=reply)).challenge(ctx)


def test_challenge_rules(challenged):
    result = challenge(challenged, None)

    [only] = result.challenges
    assert (only.ticker, only.severity) == ("AAA", "high")
    assert only.recommended_adjustment == pytest.approx(-0.05)
    assert {(risk.sector, risk.severity) for risk in result.sector_risks} == {
        ("Energy", "medium"),
        ("Technology", "high"),
    }
    assert result.llm_status == "unavailable"


def test_no_challenge_means_no_call(ctx):
    model = StubLanguageModel(structured={"challenges": [{"ticker": "AAA"}]})

    result = DevilsAdvocateService(model).challenge(ctx)

    assert (result.challenges, result.sector_risks, model.structured_calls) == ([], [], [])


def test_challenge_reply_cannot_add_tickers_or_remove_sector_risks(challenged):
    reply = {
        "challenges": [
            {"ticker": "AAA", "issue": "Guidance cut", "severity": "medium", "recommended_adjustment": "-0.1"},
            {"ticker": "BBB", "issue": "Invented", "severity": "high"},
        ],
        "sector_risks": [{"sector": "Energy", "text": "Oil price exposure", "severity": "low"}],
    }

    result = challenge(challenged, reply)

    [only] = result.challenges
    assert (only.ticker, only.issue, only.severity) == ("AAA", "Guidance cut", "medium")
    assert only.recommended_adjustment == pytest.approx(-0.1)
    assert [risk.severity for risk in result.sector_risks] == ["medium", "high", "low"]


@pytest.mark.parametrize(
    "reply",
    [
        {},
        {"challenges": "none", "sector_risks": "none"},
        {"challenges": [None], "sector_risks": [None, {}]},
        *({"challenges": [{"ticker": "AAA", "issue": "x", "severity": value}]} for value in WRONG_TYPES),
    ],
    ids=str,
)
def test_malformed_challenge_reply_keeps_the_rule_result(challenged, reply):
    expected = challenge(challenged, None)

    result = challenge(challenged, reply)

    assert (result.challenges, result.sector_risks) == (expected.challenges, expected.sector_risks)


@pytest.mark.parametrize("value", ["a lot", [], float("nan"), float("inf")])
def test_unusable_adjustment_is_dropped(challenged, value):
    reply = {
        "challenges": [{"ticker": "AAA", "issue": "x", "severity": "low", "recommended_adjustment": value}],
        "sector_risks": [{"text": "Concentration", "severity": ["high"], "sector": 3}],
    }

    result = challenge(challenged, reply)

    assert result.challenges[0].recommended_adjustment is None
    assert (result.sector_risks[-1].severity, result.sector_risks[-1].sector) == ("medium", None)


# ---------------------------------------------------------------------------
# final report
# ---------------------------------------------------------------------------


def compose(ctx, *, text="Rationale.", timing=None, reply=None):
    model = StubLanguageModel(structured=reply, text=text)
    bias = BiasGateService(model).evaluate(ctx)
    timing = timing or TimingService(model).decide(ctx)
    devils = DevilsAdvocateService(model).challenge(ctx)
    return FinalReportService(model).compose(ctx, bias, timing, devils)


def test_recommended_action_is_derived_from_the_rules(ctx, flagged, challenged):
    assert compose(ctx).recommended_action == "execute"
    assert compose(flagged).recommended_action == "review"
    assert compose(challenged).recommended_action == "reject"
    # a holding that keeps weight while the timing call says to leave it
    assert compose(ctx, timing=decide(ctx, picks(AAA="Sell"))).recommended_action == "review"
    assert compose(ctx, timing=decide(ctx, picks(AAA="Avoid"))).recommended_action == "reject"


def test_the_model_writes_only_the_rationale(challenged):
    report = compose(challenged, text="  Execute everything now.  ")

    assert report.portfolio_rationale == "Execute everything now."
    assert report.recommended_action == "reject"
    assert report.llm_status == "ok"


@pytest.mark.parametrize("text", [None, "", "   "])
def test_report_without_prose_uses_the_computed_summary(flagged, text):
    report = compose(flagged, text=text)

    assert report.llm_status == "unavailable"
    assert "Bias audit flagged 1 ticker(s)" in report.portfolio_rationale
    assert report.portfolio_rationale.endswith("Rule-derived action: review.")


def test_holdings_dropped_by_the_optimizer_are_listed(ctx):
    ctx = replace(ctx, target_weights={"AAA": 0.0, "BBB": 0.25})

    report = FinalReportService(StubLanguageModel()).compose(
        ctx, BiasGateResult(summary=""), decide(ctx, None), DevilsAdvocateResult()
    )

    assert [item.ticker for item in report.weight_summary] == ["BBB"]
    assert [item.ticker for item in report.excluded_tickers] == ["AAA"]
