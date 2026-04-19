"""final decision report.

everything except the `portfolio_rationale` paragraph is computed
deterministically. the llm only writes the narrative. recommended_action is
derived from the other three blocks by rule.
"""
from __future__ import annotations

import json
import logging
import statistics
from typing import Mapping

from app.clients.openai_client import OpenAIClient
from app.schemas.decision import (
    BiasGateResult,
    DevilsAdvocateResult,
    ExcludedTicker,
    FinalDecisionReport,
    RecommendedAction,
    TimingResult,
    WeightSummaryItem,
)
from app.services.llm.context import DecisionContext


logger = logging.getLogger(__name__)

WEIGHT_INCLUDED = 0.005
CONFIDENCE_TO_SCORE = {"High": 1.0, "Medium": 0.6, "Low": 0.3}

SYSTEM_PROMPT = (
    "You are a portfolio strategist writing a short decision brief for the "
    "user. Use the bias audit, timing calls, devil's advocate critiques, and "
    "final weights as inputs. Write in plain English, 2-3 short paragraphs. "
    "Be specific — cite tickers and numbers. No disclaimers, no headings, no "
    "bullet lists."
)

USER_TEMPLATE = """Final weights (target):
{weights}

Bias flags:
{bias_flags}

Timing decisions (conflicts highlighted):
{timing_decisions}

Devil's advocate challenges:
{challenges}

Sector exposure:
{sector_exposure}

Write a 2-3 paragraph rationale covering (a) why these weights, (b) the
flagged risks, (c) timing/news conflicts. Respond with the prose only — no
preamble, no markdown headings, no code fences."""


class FinalReportService:
    def __init__(self, openai_client: OpenAIClient | None = None) -> None:
        self.openai_client = openai_client or OpenAIClient()

    def compose(
        self,
        ctx: DecisionContext,
        bias: BiasGateResult,
        timing: TimingResult,
        devils: DevilsAdvocateResult,
    ) -> FinalDecisionReport:
        confidence_by_ticker = {d.ticker: d.confidence for d in timing.decisions}
        weight_summary = _build_weight_summary(ctx, confidence_by_ticker)
        excluded = _build_excluded(ctx, bias, timing)
        signals_used = _build_signals_used(ctx, timing)
        bias_controls = _build_bias_controls(bias)
        mean_conf = _mean_confidence(confidence_by_ticker)
        recommended = _decide_action(ctx, bias, devils, timing)

        user_prompt = USER_TEMPLATE.format(
            weights=_fmt_weights(weight_summary),
            bias_flags=_fmt_bias(bias),
            timing_decisions=_fmt_timing(timing),
            challenges=_fmt_challenges(devils),
            sector_exposure=json.dumps(
                {k: round(v, 3) for k, v in ctx.sector_exposure.items()},
                indent=2,
            ),
        )

        # prose only — no json parsing. avoids multi-line string escaping
        # failures we saw when routing rationales through json_object mode.
        rationale_text = self.openai_client.generate_analysis(
            prompt=user_prompt,
            system_override=SYSTEM_PROMPT,
            max_completion_tokens=2000,
        )

        if not rationale_text or not rationale_text.strip():
            rationale = _fallback_rationale(
                weight_summary, bias, timing, devils, recommended
            )
            return FinalDecisionReport(
                portfolio_rationale=rationale,
                recommended_action=recommended,
                signals_used=signals_used,
                bias_controls_applied=bias_controls,
                excluded_tickers=excluded,
                weight_summary=weight_summary,
                mean_confidence=mean_conf,
                llm_status="unavailable",
            )

        rationale = rationale_text.strip()
        status = "ok"

        return FinalDecisionReport(
            portfolio_rationale=rationale,
            recommended_action=recommended,
            signals_used=signals_used,
            bias_controls_applied=bias_controls,
            excluded_tickers=excluded,
            weight_summary=weight_summary,
            mean_confidence=mean_conf,
            llm_status=status,
        )


def _build_weight_summary(
    ctx: DecisionContext,
    confidence_by_ticker: Mapping[str, str],
) -> list[WeightSummaryItem]:
    items: list[WeightSummaryItem] = []
    for symbol, weight in ctx.target_weights.items():
        if weight < WEIGHT_INCLUDED:
            continue
        conf = confidence_by_ticker.get(symbol, "Medium")
        items.append(
            WeightSummaryItem(
                ticker=symbol,
                weight=round(float(weight), 4),
                confidence=conf if conf in CONFIDENCE_TO_SCORE else "Medium",
            )
        )
    items.sort(key=lambda item: item.weight, reverse=True)
    return items


def _build_excluded(
    ctx: DecisionContext,
    bias: BiasGateResult,
    timing: TimingResult,
) -> list[ExcludedTicker]:
    excluded: dict[str, str] = {}
    for symbol in ctx.symbols:
        target = float(ctx.target_weights.get(symbol, 0.0))
        current = float(ctx.current_weights.get(symbol, 0.0))
        if target < WEIGHT_INCLUDED < current:
            excluded[symbol] = f"dropped from {current:.1%} to 0% by the optimizer"

    for flag in bias.flags:
        target = float(ctx.target_weights.get(flag.ticker, 0.0))
        if target < WEIGHT_INCLUDED and flag.ticker not in excluded:
            excluded[flag.ticker] = f"{flag.bias_type}: {flag.reason}"

    for decision in timing.decisions:
        if decision.decision == "Avoid":
            target = float(ctx.target_weights.get(decision.ticker, 0.0))
            if target < WEIGHT_INCLUDED:
                excluded.setdefault(decision.ticker, f"timing=Avoid: {decision.justification}")

    return [ExcludedTicker(ticker=t, reason=r) for t, r in excluded.items()]


def _build_signals_used(ctx: DecisionContext, timing: TimingResult) -> list[str]:
    signals = ["technical"]
    if any(v != 0.0 for v in ctx.sentiment.values()):
        signals.append("sentiment")
    if any(v != 0.0 for v in ctx.prediction.values()):
        signals.append("prediction")
    if any(h for h in ctx.headlines_by_ticker.values()):
        signals.append("news")
    if timing.llm_status == "ok":
        signals.append("llm_timing")
    return signals


def _build_bias_controls(bias: BiasGateResult) -> list[str]:
    controls = {f.bias_type for f in bias.flags}
    ordered = [
        "overfitting",
        "confirmation",
        "coverage_bias",
        "insufficient_history",
        "lookahead",
        "downside_risk",
        "unsupported_signal",
    ]
    return [c for c in ordered if c in controls]


def _mean_confidence(confidence_by_ticker: Mapping[str, str]) -> float:
    if not confidence_by_ticker:
        return 0.0
    scores = [CONFIDENCE_TO_SCORE.get(v, 0.5) for v in confidence_by_ticker.values()]
    return round(float(statistics.fmean(scores)), 3)


def _decide_action(
    ctx,
    bias: BiasGateResult,
    devils: DevilsAdvocateResult,
    timing: TimingResult,
) -> RecommendedAction:
    """
    derives execute/review/reject from the audited data.

    all visible risks must feed in: challenge severities, sector-risk
    severities, bias flag count, guardrail overrides, and hard contradictions
    where a held ticker has timing=Avoid/Sell.
    """
    weighted = ctx.target_weights

    # hard contradictions: optimizer gave weight AND llm/rules said get out.
    has_avoid_with_weight = any(
        d.decision == "Avoid" and weighted.get(d.ticker, 0.0) >= 0.02
        for d in timing.decisions
    )
    has_sell_with_weight = any(
        d.decision == "Sell" and weighted.get(d.ticker, 0.0) >= 0.02
        for d in timing.decisions
    )

    high_challenge = any(c.severity == "high" for c in devils.challenges)
    high_sector = any(r.severity == "high" for r in devils.sector_risks)
    if (
        high_challenge
        or high_sector
        or has_avoid_with_weight
        or len(bias.flags) >= 3
    ):
        return "reject"

    medium_challenge = any(c.severity == "medium" for c in devils.challenges)
    medium_sector = any(r.severity == "medium" for r in devils.sector_risks)
    any_guardrail = any(d.guardrail_triggered for d in timing.decisions)
    if (
        medium_challenge
        or medium_sector
        or any_guardrail
        or has_sell_with_weight
        or len(bias.flags) >= 1
    ):
        return "review"

    return "execute"


def _fmt_weights(items: list[WeightSummaryItem]) -> str:
    return json.dumps(
        [{"ticker": i.ticker, "weight": i.weight, "confidence": i.confidence} for i in items],
        indent=2,
    )


def _fmt_bias(bias: BiasGateResult) -> str:
    return json.dumps(
        [{"ticker": f.ticker, "bias_type": f.bias_type, "reason": f.reason} for f in bias.flags],
        indent=2,
    )


def _fmt_timing(timing: TimingResult) -> str:
    return json.dumps(
        [
            {
                "ticker": d.ticker,
                "decision": d.decision,
                "confidence": d.confidence,
                "llm_decision": d.llm_decision,
                "allowed_set": d.allowed_set,
                "guardrail_triggered": d.guardrail_triggered,
                "key_drivers": d.key_drivers,
                "caveats": d.caveats,
            }
            for d in timing.decisions
        ],
        indent=2,
    )


def _fmt_challenges(devils: DevilsAdvocateResult) -> str:
    return json.dumps(
        {
            "challenges": [
                {
                    "ticker": c.ticker,
                    "issue": c.issue,
                    "severity": c.severity,
                    "headline_context": c.headline_context,
                    "recommended_adjustment": c.recommended_adjustment,
                }
                for c in devils.challenges
            ],
            "sector_risks": [
                {"sector": r.sector, "text": r.text, "severity": r.severity}
                for r in devils.sector_risks
            ],
        },
        indent=2,
    )


def _fallback_rationale(
    weight_summary: list[WeightSummaryItem],
    bias: BiasGateResult,
    timing: TimingResult,
    devils: DevilsAdvocateResult,
    action: RecommendedAction,) -> str: # this function is used to fallback the rationale if the llm fails to generate a rationale
    top = ", ".join(f"{i.ticker} ({i.weight:.1%})" for i in weight_summary[:5])
    conflicts = sum(1 for d in timing.decisions if d.guardrail_triggered)
    return (
        f"Portfolio concentrates on {top or 'no assets'}. "
        f"Bias audit flagged {len(bias.flags)} ticker(s). "
        f"Devil's advocate raised {len(devils.challenges)} challenge(s) "
        f"and {len(devils.sector_risks)} sector risk(s). "
        f"{conflicts} timing conflict(s) detected. "
        f"Rule-derived action: {action}."
    )
