"""devil's advocate: challenges recommendations when news or concentration
contradict the optimizer.

rule layer flags: (a) high weight with negative sentiment, (b) sector
concentration above the configured cap. the llm adds headline context and
severity calibration. it cannot invent new challenges for tickers that were
not already flagged.
"""
from __future__ import annotations

import json
import logging
import math
from typing import get_args

from app.clients.openai_client import OpenAIClient
from app.schemas.decision import Challenge, DevilsAdvocateResult, SectorRisk, Severity
from app.services.llm.context import DecisionContext


logger = logging.getLogger(__name__)

ALLOWED_SEVERITY = set(get_args(Severity))

NEG_SENTIMENT_SOFT = -0.15
NEG_SENTIMENT_HARD = -0.35
WEIGHT_OVERWEIGHT_RATIO = 0.90

SYSTEM_PROMPT = (
    "You are a contrarian portfolio critic. You receive pre-flagged tickers "
    "and sector concerns. For each flag, cite a concrete headline if one is "
    "provided and calibrate severity (high|medium|low). You MUST NOT introduce "
    "new tickers. Respond with valid JSON."
)

USER_TEMPLATE = """Deterministic challenges already identified:
{challenges}

Current sector exposure (target weights):
{sector_exposure}

Recent headlines by ticker:
{headlines}

Task: for each challenge, keep the same ticker and add:
- a short `issue` sentence
- a `severity` from high|medium|low
- optional `headline_context` quoting a concrete headline
- optional `recommended_adjustment` as a float delta on the weight (e.g. -0.05)

You may also return `sector_risks`: each item has `text` (short sentence),
`severity` (high|medium|low), and optional `sector` (the sector name).

Return JSON exactly like:
{{
  "challenges": [
    {{"ticker":"AAA","issue":"...","severity":"medium",
      "headline_context":"...","recommended_adjustment":-0.05}}
  ],
  "sector_risks": [
    {{"sector":"Technology","text":"...","severity":"medium"}}
  ]
}}
"""


class DevilsAdvocateService:
    def __init__(self, openai_client: OpenAIClient | None = None) -> None:
        self.openai_client = openai_client or OpenAIClient()

    def challenge(self, ctx: DecisionContext) -> DevilsAdvocateResult:
        rule_challenges = self._rule_based(ctx)
        rule_sector_risks = self._rule_sector_risks(ctx)

        if not rule_challenges and not rule_sector_risks:
            return DevilsAdvocateResult(
                challenges=[],
                sector_risks=[],
                llm_status="ok",
            )

        allowed_tickers = {c.ticker for c in rule_challenges}

        user_prompt = USER_TEMPLATE.format(
            challenges=_fmt_challenges(rule_challenges),
            sector_exposure=json.dumps(
                {k: round(v, 3) for k, v in ctx.sector_exposure.items()},
                indent=2,
            ),
            headlines=_fmt_headlines(ctx, allowed_tickers),
        )
        parsed = self.openai_client.generate_structured(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            max_output_tokens=1500,
        )

        if parsed is None:
            return DevilsAdvocateResult(
                challenges=rule_challenges,
                sector_risks=rule_sector_risks,
                llm_status="unavailable",
            )

        enriched = self._merge(parsed, rule_challenges, allowed_tickers)
        merged_sector_risks = _merge_sector_risks(rule_sector_risks, parsed.get("sector_risks"))

        return DevilsAdvocateResult(
            challenges=enriched,
            sector_risks=merged_sector_risks,
            llm_status="ok",
        )

    def _rule_based(self, ctx: DecisionContext) -> list[Challenge]: # this function is used to flag the tickers based on the rules
        challenges: list[Challenge] = []
        overweight_threshold = ctx.max_weight_per_asset * WEIGHT_OVERWEIGHT_RATIO

        for symbol in ctx.symbols:
            weight = float(ctx.target_weights.get(symbol, 0.0))
            sentiment = float(ctx.sentiment.get(symbol, 0.0))

            if weight < 0.02:
                continue

            if weight >= overweight_threshold and sentiment <= NEG_SENTIMENT_SOFT:
                severity: Severity = "high" if sentiment <= NEG_SENTIMENT_HARD else "medium"
                challenges.append(
                    Challenge(
                        ticker=symbol,
                        issue=(
                            f"weight {weight:.1%} near the per-asset cap with "
                            f"sentiment {sentiment:+.2f}"
                        ),
                        severity=severity,
                        headline_context=None,
                        recommended_adjustment=-min(0.05, weight * 0.3),
                    )
                )

        return challenges

    def _rule_sector_risks(self, ctx: DecisionContext) -> list[SectorRisk]: # with this function we are flagging the sectors based on the rules
        risks: list[SectorRisk] = []
        cap = ctx.max_weight_per_sector
        for sector, exposure in ctx.sector_exposure.items():
            if exposure > cap:
                risks.append(
                    SectorRisk(
                        sector=sector,
                        text=(
                            f"{sector} exposure {exposure:.1%} exceeds configured cap {cap:.1%}"
                        ),
                        severity="high",
                    )
                )
            elif exposure > cap * 0.9 and sector != "Unknown":
                risks.append(
                    SectorRisk(
                        sector=sector,
                        text=(
                            f"{sector} exposure {exposure:.1%} is close to the cap {cap:.1%}"
                        ),
                        severity="medium",
                    )
                )
        return risks

    def _merge(
        self,
        parsed: dict,
        rule_challenges: list[Challenge],
        allowed_tickers: set[str],
    ) -> list[Challenge]:
        raw = parsed.get("challenges") or []
        if not isinstance(raw, list):
            return rule_challenges

        enriched_by_ticker: dict[str, Challenge] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            ticker = str(item.get("ticker", "")).upper()
            if ticker not in allowed_tickers:
                continue
            severity = item.get("severity")
            if not isinstance(severity, str) or severity not in ALLOWED_SEVERITY:
                continue
            issue = str(item.get("issue", "")).strip()
            if not issue:
                continue
            headline_ctx = item.get("headline_context")
            adj = item.get("recommended_adjustment")
            adj_value: float | None
            try:
                adj_value = float(adj) if adj is not None else None
            except (TypeError, ValueError):
                adj_value = None
            # json.loads accepts NaN and Infinity, which cannot be sent back as json
            if adj_value is not None and not math.isfinite(adj_value):
                adj_value = None

            enriched_by_ticker[ticker] = Challenge(
                ticker=ticker,
                issue=issue[:500],
                severity=severity,
                headline_context=(
                    str(headline_ctx).strip()[:240] if isinstance(headline_ctx, str) else None
                ),
                recommended_adjustment=adj_value,
            )

        merged: list[Challenge] = []
        for challenge in rule_challenges:
            merged.append(enriched_by_ticker.get(challenge.ticker, challenge))
        return merged


def _merge_sector_risks(
    rule_risks: list[SectorRisk],
    llm_risks,
) -> list[SectorRisk]:
    """
    keep rule-based risks verbatim (they carry the hard cap severity) and
    append LLM narrative risks after, skipping duplicates by text.
    """
    merged: list[SectorRisk] = list(rule_risks)
    seen = {r.text.strip().lower() for r in rule_risks}
    if not isinstance(llm_risks, list):
        return merged

    for item in llm_risks:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        severity = item.get("severity")
        if not isinstance(severity, str) or severity not in ALLOWED_SEVERITY:
            severity = "medium"
        sector = item.get("sector")
        merged.append(
            SectorRisk(
                sector=sector if isinstance(sector, str) else None,
                text=text[:240],
                severity=severity,
            )
        )
        seen.add(key)
    return merged


def _fmt_challenges(challenges: list[Challenge]) -> str: # this function is used to format the challenges
    return json.dumps(
        [
            {
                "ticker": c.ticker,
                "rule_issue": c.issue,
                "rule_severity": c.severity,
                "rule_adjustment": c.recommended_adjustment,
            }
            for c in challenges
        ],
        indent=2,
    )


def _fmt_headlines(ctx: DecisionContext, tickers: set[str]) -> str: # this function is used to format the headlines
    out = {}
    for symbol in tickers:
        items = ctx.headlines_by_ticker.get(symbol, [])[:3]
        out[symbol] = [
            {"title": h.title[:200], "sentiment": h.sentiment_label}
            for h in items
        ]
    return json.dumps(out, indent=2)
