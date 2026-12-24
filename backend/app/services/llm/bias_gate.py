"""bias gate: flags survivorship / overfitting / unsupported-signal / downside risk.

deterministic rules fire first. the llm can only enrich reason/bias_type for
tickers already flagged; it cannot add tickers or invent new ones.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import get_args

from app.clients.openai_client import OpenAIClient
from app.schemas.decision import BiasFlag, BiasGateResult, BiasType
from app.services.llm.context import DecisionContext


logger = logging.getLogger(__name__)

SHARPE_HIGH = 1.5
COVERAGE_INSUFFICIENT = 0.60
MAX_DD_TRIGGER = -0.30
WEIGHT_ASSIGNED = 0.02
RECENT_NEWS_DAYS = 7

ALLOWED_BIAS_TYPES = set(get_args(BiasType)) # this is the list of allowed bias types



SYSTEM_PROMPT = (
    "You are a quantitative bias auditor. You receive a pre-filtered list of " # this is the role of the bias gate
    "tickers already flagged by deterministic rules. You may only enrich the " # this is the input of the bias gate
    "reason and bias_type for those tickers. You MUST NOT add tickers that are " # this is the output of the bias gate
    "not in the candidate list. Always respond with valid JSON." # this is the output format of the bias gate
)

USER_TEMPLATE = """Candidate flags (deterministic rules already fired):
{candidates}

Per-ticker metrics:
{metrics}

Recent headlines by ticker (empty list = no news in window):
{headlines}

Task: for each candidate ticker, produce a richer `reason` and pick the best
`bias_type` from: overfitting, confirmation, coverage_bias, insufficient_history,
lookahead, downside_risk, unsupported_signal.

Return JSON exactly like:
{{
  "flags": [
    {{"ticker": "AAA", "reason": "...", "bias_type": "unsupported_signal"}} 
  ],
  "summary": "one-sentence audit summary"
}}

Do not include tickers outside the candidate list.
"""
# with this template we are telling the llm what to do and what to return because we need to have a structured output to parse it later

class BiasGateService:
    def __init__(self, openai_client: OpenAIClient | None = None) -> None:
        self.openai_client = openai_client or OpenAIClient()

    def evaluate(self, ctx: DecisionContext) -> BiasGateResult:
        deterministic = self._rule_based_flags(ctx)
        if not deterministic:
            return BiasGateResult(
                flags=[],
                summary="no deterministic bias flags triggered",
                llm_status="ok",
            )

        candidate_tickers = {flag.ticker for flag in deterministic}

        user_prompt = USER_TEMPLATE.format(
            candidates=_fmt_candidates(deterministic),
            metrics=_fmt_metrics(ctx, candidate_tickers),
            headlines=_fmt_headlines(ctx, candidate_tickers),
        )

        parsed = self.openai_client.generate_structured(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            max_output_tokens=1800,
        )

        if parsed is None:
            summary = (
                f"deterministic rules only: {len(deterministic)} flag(s) triggered"
            )
            return BiasGateResult(
                flags=deterministic,
                summary=summary,
                llm_status="unavailable",
            )

        enriched = self._merge_llm_output(parsed, deterministic, candidate_tickers)
        summary = str(parsed.get("summary") or "bias audit complete").strip()

        return BiasGateResult(flags=enriched, summary=summary, llm_status="ok")

    def _rule_based_flags(self, ctx: DecisionContext) -> list[BiasFlag]: # this is the function that will be used to flag the tickers
        flags: list[BiasFlag] = []
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=RECENT_NEWS_DAYS)

        for symbol in ctx.symbols:
            metrics = ctx.per_ticker_metrics.get(symbol)
            weight = float(ctx.target_weights.get(symbol, 0.0)) # this is the weight of the ticker in the portfolio

            if metrics is None:
                continue

            if metrics.coverage_ratio < COVERAGE_INSUFFICIENT:
                flags.append(
                    BiasFlag(
                        ticker=symbol,
                        reason=(
                            f"only {metrics.coverage_ratio:.0%} of the portfolio "
                            "window has observations for this ticker"
                        ),
                        bias_type="insufficient_history",
                    )
                )
                continue

            recent_headlines = [
                h for h in ctx.headlines_by_ticker.get(symbol, [])
                if h.published_at is not None and _as_utc(h.published_at) >= cutoff
            ]
            if metrics.sharpe > SHARPE_HIGH and not recent_headlines:
                flags.append(
                    BiasFlag(
                        ticker=symbol,
                        reason=(
                            f"annualized sharpe {metrics.sharpe:.2f} without news "
                            f"in the last {RECENT_NEWS_DAYS} days"
                        ),
                        bias_type="unsupported_signal",
                    )
                )
                continue

            if metrics.max_drawdown < MAX_DD_TRIGGER and weight > WEIGHT_ASSIGNED:
                flags.append(
                    BiasFlag(
                        ticker=symbol,
                        reason=(
                            f"max drawdown {metrics.max_drawdown:.0%} with "
                            f"target weight {weight:.1%}"
                        ),
                        bias_type="downside_risk",
                    )
                )

        return flags

    def _merge_llm_output( # here we are merging the llm output with the deterministic flags 
        self,
        parsed: dict,
        deterministic: list[BiasFlag],
        candidate_tickers: set[str],
    ) -> list[BiasFlag]:
        raw_flags = parsed.get("flags") or []
        if not isinstance(raw_flags, list):
            logger.warning("bias gate llm returned non-list flags, keeping deterministic")
            return deterministic

        enriched_by_ticker: dict[str, BiasFlag] = {}
        for item in raw_flags:
            if not isinstance(item, dict):
                continue
            ticker = str(item.get("ticker", "")).upper()
            if ticker not in candidate_tickers:
                continue
            bias_type = item.get("bias_type")
            if not isinstance(bias_type, str) or bias_type not in ALLOWED_BIAS_TYPES:
                continue
            reason = str(item.get("reason", "")).strip()
            if not reason:
                continue
            enriched_by_ticker[ticker] = BiasFlag(
                ticker=ticker,
                reason=reason,
                bias_type=bias_type,
            )

        # keep deterministic flag if llm skipped it
        merged: list[BiasFlag] = []
        for flag in deterministic:
            merged.append(enriched_by_ticker.get(flag.ticker, flag))
        return merged


def _fmt_candidates(flags: list[BiasFlag]) -> str: 
    return json.dumps(
        [
            {"ticker": f.ticker, "rule_bias_type": f.bias_type, "rule_reason": f.reason}
            for f in flags
        ],
        indent=2,
    )


def _fmt_metrics(ctx: DecisionContext, tickers: set[str]) -> str: 
    rows = []
    for symbol in tickers:
        m = ctx.per_ticker_metrics.get(symbol)
        if m is None:
            continue
        rows.append(
            {
                "ticker": symbol,
                "sharpe": round(m.sharpe, 3),
                "max_drawdown": round(m.max_drawdown, 3),
                "coverage": round(m.coverage_ratio, 2),
                "target_weight": round(ctx.target_weights.get(symbol, 0.0), 4),
                "sentiment": round(ctx.sentiment.get(symbol, 0.0), 3),
            }
        )
    return json.dumps(rows, indent=2)


def _fmt_headlines(ctx: DecisionContext, tickers: set[str]) -> str:
    rows = {}
    for symbol in tickers:
        hs = ctx.headlines_by_ticker.get(symbol, [])[:3]
        rows[symbol] = [
            {"title": h.title[:160], "sentiment": h.sentiment_label}
            for h in hs
        ]
    return json.dumps(rows, indent=2)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
