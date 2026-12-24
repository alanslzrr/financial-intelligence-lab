"""per-ticker timing: Buy / Hold / Sell / Avoid.

design
------
rules are guardrails, not a competing decision. they produce an *allowed
set* per ticker ("you can't recommend Buy when drawdown is catastrophic").
the LLM then makes the actual call within that allowed set, using rich
context (technicals, predictions, sentiment, fundamentals, headlines).

if the LLM picks a decision outside the allowed set, we force-downgrade
to the closest allowed option and record `guardrail_triggered=True` so
the ui can show an audit badge. this is the anti-hallucination safety net
— it never produces a silent override.

rationale: the rule layer has very little information (sharpe + sentiment
score + prediction scalar). it cannot compete with the LLM on judgment,
but it *can* rule out clearly bad calls. letting rules veto rather than
decide avoids the merge-produces-Hold pathology we had before.
"""
from __future__ import annotations

import json
import logging
from typing import get_args

from app.clients.openai_client import OpenAIClient
from app.schemas.decision import TimingChoice, TimingDecision, TimingResult
from app.services.llm.context import DecisionContext, FundamentalsSnapshot, TechnicalSnapshot


logger = logging.getLogger(__name__)

ALLOWED_CHOICES: set[TimingChoice] = set(get_args(TimingChoice))
ALL_CHOICES: list[TimingChoice] = ["Buy", "Hold", "Sell", "Avoid"]

# guardrail thresholds — each one can only *remove* choices from the allowed
# set, never add. tight enough to be informative, loose enough to give the
# LLM room to actually judge.
DRAWDOWN_EXTREME = -0.50           # > 50% max drawdown
WEIGHT_SIZABLE = 0.10              # >= 10% target weight
SENTIMENT_VERY_NEGATIVE = -0.40    # strong bearish sentiment
PREDICTION_NEGATIVE = -0.02        # LSTM 5-day forecast < -2%
SHARPE_VERY_POOR = -0.50
RSI_OVERBOUGHT = 80                # classic extreme overbought
RSI_OVERSOLD = 20                  # classic extreme oversold

SYSTEM_PROMPT = (
    "You are a short-term equity timing analyst. You weigh technical indicators, " 
    "model forecasts, fundamentals, sentiment, and recent news together. You are "
    "constrained to pick a decision from a provided allowed_set per ticker — do " 
    "not pick outside it. For each ticker, produce a decision, 2-4 short " 
    "key_drivers (concrete factors that shaped the call), 0-2 caveats (what " 
    "could flip it), a confidence level, and a 2-3 sentence justification. "
    "Respond with valid JSON.\n\n" # can be redundant but in a some case is useful to have it
    "Scale reference for model_signals:\n"
    "- `finbert_sentiment` is a signed score on [-1, +1] aggregated from " # this is the finbert sentiment of the timing service (we provide in raw for more context)
    "FinBERT softmax outputs over recent headlines. ≥ +0.20 positive, " # in the finbert output we use the softmax output to get the sentiment score but i think here is not helpful if have the raw data
    "≤ -0.20 negative, between is neutral. Magnitude reflects strength AND "
    "news volume, so near-zero can mean either balanced coverage or thin "
    "coverage — check `recent_headlines` count before weighting it heavily.\n"
    "- `lstm_5d_return` is the model's expected 5-trading-day price return "
    "as a decimal (0.02 = +2%). Treat ≥ +0.01 as bullish, ≤ -0.01 bearish.\n"
    "- `risk.sharpe` is annualized; > 0.8 is strong, < 0 is poor.\n"
    "- `technicals.rsi_14` uses the standard 14-day window; > 70 overbought, "
    "< 30 oversold.\n"
)

USER_TEMPLATE = """Portfolio context:
Target weights (top): {top_weights}
Sector exposure: {sector_exposure}

Per-ticker dossier:
{dossiers}

Task: for each ticker, output one decision FROM ITS allowed_set and nothing
else. Use the technical momentum, 5-day forecast, sentiment, fundamentals,
and headlines together. Prefer decisions that are defensible from more than
one signal. If only headlines point one way but the quant signals disagree,
acknowledge that in caveats.

Return JSON exactly like:
{{
  "decisions": [
    {{
      "ticker": "AAA",
      "decision": "Hold",
      "confidence": "Medium",
      "key_drivers": ["RSI 62 overbought", "5d return +6%", "positive earnings headline"],
      "caveats": ["LSTM forecasts negative 5d return"],
      "justification": "short prose, 2-3 sentences"
    }}
  ]
}}

You MUST include every ticker listed. Do not add tickers. The decision must
be in the ticker's allowed_set — picks outside will be rejected.
"""


class TimingService:
    def __init__(self, openai_client: OpenAIClient | None = None) -> None:
        self.openai_client = openai_client or OpenAIClient()

    def decide(self, ctx: DecisionContext) -> TimingResult:
        if not ctx.symbols:
            return TimingResult(decisions=[], llm_status="ok")

        # phase A: guardrails
        guardrails = {
            symbol: _compute_guardrails(ctx, symbol) for symbol in ctx.symbols
        }

        # phase B: LLM call with rich context
        user_prompt = USER_TEMPLATE.format(
            top_weights=_fmt_top_weights(ctx),
            sector_exposure=json.dumps(
                {k: round(v, 3) for k, v in ctx.sector_exposure.items()},
                indent=2,
            ),
            dossiers=_fmt_dossiers(ctx, guardrails),
        )

        # timing's prompt is large (rich per-ticker dossier × N tickers) and
        # gpt-5-mini is a reasoning model — max_output_tokens has to cover
        # BOTH the internal reasoning tokens AND the structured content.
        # timeout budget is generous because the LLM output IS the feature;
        # the deterministic fallback is a safety net, not an acceptable
        # normal outcome. observed runs fit in 30-60s; 90s absorbs the tail, so we mantain the 90s timeout
        parsed = self.openai_client.generate_structured(
            system=SYSTEM_PROMPT,
            user=user_prompt,
            max_output_tokens=8000,
            timeout_seconds=90.0,
        )

        if parsed is None:
            # llm unavailable — fall back to the least-committal choice in
            # each allowed_set. we never emit an unvalidated decision.
            decisions = [
                _deterministic_fallback(symbol, guardrails[symbol])
                for symbol in ctx.symbols
            ]
            return TimingResult(decisions=decisions, llm_status="unavailable")

        llm_by_ticker = _parse_llm_decisions(parsed, set(ctx.symbols))

        # phase C: validate each LLM decision against its allowed set
        decisions: list[TimingDecision] = []
        for symbol in ctx.symbols:
            allowed, reasons = guardrails[symbol]
            llm_payload = llm_by_ticker.get(symbol)

            if llm_payload is None:
                decisions.append(_deterministic_fallback(symbol, (allowed, reasons)))
                continue

            llm_choice = llm_payload["decision"]
            if llm_choice not in allowed:
                final, triggered = _closest_allowed(llm_choice, allowed), True
            else:
                final, triggered = llm_choice, False

            decisions.append(
                TimingDecision(
                    ticker=symbol,
                    decision=final,
                    confidence=llm_payload["confidence"] if not triggered else "Low",
                    justification=llm_payload["justification"],
                    llm_decision=llm_choice,
                    allowed_set=list(allowed),
                    guardrail_triggered=triggered,
                    guardrail_reasons=reasons if triggered else [],
                    key_drivers=llm_payload["key_drivers"],
                    caveats=llm_payload["caveats"] + (
                        [f"guardrail override from {llm_choice} to {final}"]
                        if triggered
                        else []
                    ),
                )
            )

        return TimingResult(decisions=decisions, llm_status="ok")


# guardrails


def _compute_guardrails(
    ctx: DecisionContext,
    symbol: str,
) -> tuple[list[TimingChoice], list[str]]:
    """
    returns (allowed_set, reasons_for_removals).

    rules only *remove* choices. if everything gets removed we degrade to
    {"Hold"} to keep the allowed_set non-empty.
    """
    allowed: set[TimingChoice] = set(ALL_CHOICES)
    reasons: list[str] = []

    metrics = ctx.per_ticker_metrics.get(symbol)
    sentiment = float(ctx.sentiment.get(symbol, 0.0))
    prediction = float(ctx.prediction.get(symbol, 0.0))
    target_weight = float(ctx.target_weights.get(symbol, 0.0))
    technical = ctx.technicals_by_ticker.get(symbol)

    # 1. catastrophic drawdown with sizable weight blocks Buy
    if (
        metrics
        and metrics.max_drawdown < DRAWDOWN_EXTREME
        and target_weight >= WEIGHT_SIZABLE
    ):
        if "Buy" in allowed:
            allowed.remove("Buy")
            reasons.append(
                f"max drawdown {metrics.max_drawdown:.0%} with weight "
                f"{target_weight:.0%} — Buy disallowed"
            )

    # 2. strong bearish sentiment + negative forecast blocks Buy
    if sentiment <= SENTIMENT_VERY_NEGATIVE and prediction <= PREDICTION_NEGATIVE:
        if "Buy" in allowed:
            allowed.remove("Buy")
            reasons.append(
                f"sentiment {sentiment:+.2f} with 5d forecast "
                f"{prediction:+.2%} — Buy disallowed"
            )

    # 3. persistently poor sharpe blocks Buy
    if metrics and metrics.sharpe <= SHARPE_VERY_POOR:
        if "Buy" in allowed:
            allowed.remove("Buy")
            reasons.append(f"sharpe {metrics.sharpe:.2f} — Buy disallowed")

    # 4. extreme RSI overbought removes Buy (chasing)
    if technical and technical.rsi_14 is not None and technical.rsi_14 >= RSI_OVERBOUGHT:
        if "Buy" in allowed:
            allowed.remove("Buy")
            reasons.append(f"RSI {technical.rsi_14:.0f} (overbought) — Buy disallowed")

    # 5. extreme RSI oversold removes Sell and Avoid (capitulation)
    if technical and technical.rsi_14 is not None and technical.rsi_14 <= RSI_OVERSOLD:
        removed_any = False
        for choice in ("Sell", "Avoid"):
            if choice in allowed:
                allowed.discard(choice)
                removed_any = True
        if removed_any:
            reasons.append(
                f"RSI {technical.rsi_14:.0f} (oversold) — Sell/Avoid disallowed"
            )

    # 6. safety: if extreme sentiment negative removes all bullish
    if sentiment <= -0.6 and "Buy" in allowed:
        allowed.remove("Buy")
        reasons.append(f"sentiment {sentiment:+.2f} extreme — Buy disallowed")

    # never end with an empty allowed_set
    if not allowed:
        allowed = {"Hold"}
        reasons.append("all choices removed — defaulting to Hold")

    # preserve canonical order for nicer ui
    ordered = [c for c in ALL_CHOICES if c in allowed]
    return ordered, reasons


def _closest_allowed(
    choice: TimingChoice,
    allowed: list[TimingChoice],
) -> TimingChoice:
    """pick the allowed option closest in direction to the LLM's pick."""
    order = {"Buy": 0, "Hold": 1, "Sell": 2, "Avoid": 3}
    target = order[choice]
    return min(allowed, key=lambda c: abs(order[c] - target))


def _deterministic_fallback(
    symbol: str,
    guardrails: tuple[list[TimingChoice], list[str]],
) -> TimingDecision:
    allowed, reasons = guardrails
    # prefer Hold when available, otherwise the most conservative option
    pick: TimingChoice = "Hold" if "Hold" in allowed else allowed[-1]
    return TimingDecision(
        ticker=symbol,
        decision=pick,
        confidence="Low",
        justification="LLM unavailable — deterministic fallback within allowed set.",
        llm_decision=pick,
        allowed_set=list(allowed),
        guardrail_triggered=False,
        guardrail_reasons=reasons,
        key_drivers=[],
        caveats=["llm unavailable"],
    )


# parsing
# we add the parsing for dont have problems with the json output, maybe we can use the function call to avoid this but in some cases if i need 
# to migrate to llm local models, the json schema output is more supported and the function call is not supported in all models. 
# So we keep the parsing for now.


def _parse_llm_decisions(
    parsed: dict,
    allowed_symbols: set[str],
) -> dict[str, dict]:
    raw = parsed.get("decisions") or []
    if not isinstance(raw, list):
        return {}

    out: dict[str, dict] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        ticker = str(item.get("ticker", "")).upper()
        if ticker not in allowed_symbols:
            continue
        decision = item.get("decision")
        if not isinstance(decision, str) or decision not in ALLOWED_CHOICES:
            continue
        confidence = item.get("confidence")
        if not isinstance(confidence, str) or confidence not in {"High", "Medium", "Low"}:
            confidence = "Medium"
        justification = str(item.get("justification", "")).strip()[:600]
        if not justification:
            justification = f"rule-informed {decision} call"
        drivers = _clean_chip_list(item.get("key_drivers"), max_items=4, max_len=80)
        caveats = _clean_chip_list(item.get("caveats"), max_items=2, max_len=80)

        out[ticker] = {
            "decision": decision,
            "confidence": confidence,
            "justification": justification,
            "key_drivers": drivers,
            "caveats": caveats,
        }
    return out


def _clean_chip_list(value, *, max_items: int, max_len: int) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for raw in value:
        if not isinstance(raw, str):
            continue
        cleaned = raw.strip()
        if cleaned:
            out.append(cleaned[:max_len])
        if len(out) >= max_items:
            break
    return out


# formatting helpers for the prompt


def _fmt_top_weights(ctx: DecisionContext) -> str:
    items = sorted(
        ((s, w) for s, w in ctx.target_weights.items() if w > 0.005),
        key=lambda kv: kv[1],
        reverse=True,
    )[:10]
    return ", ".join(f"{s} {w:.1%}" for s, w in items)


def _fmt_dossiers(
    ctx: DecisionContext,
    guardrails: dict[str, tuple[list[TimingChoice], list[str]]],
) -> str:
    rows = []
    for symbol in ctx.symbols:
        allowed, reasons = guardrails[symbol]
        tech = ctx.technicals_by_ticker.get(symbol)
        fund = ctx.fundamentals_by_ticker.get(symbol)
        metrics = ctx.per_ticker_metrics.get(symbol)
        headlines = ctx.headlines_by_ticker.get(symbol, [])[:3]

        dossier = {
            "ticker": symbol,
            "sector": ctx.sector_by_ticker.get(symbol),
            "current_weight": round(ctx.current_weights.get(symbol, 0.0), 4),
            "target_weight": round(ctx.target_weights.get(symbol, 0.0), 4),
            "allowed_set": allowed,
            "guardrail_notes": reasons,
            "technicals": _tech_dict(tech),
            "risk": {
                "sharpe": round(metrics.sharpe, 3) if metrics else None,
                "max_drawdown": round(metrics.max_drawdown, 3) if metrics else None,
                "coverage": round(metrics.coverage_ratio, 2) if metrics else None,
            },
            "model_signals": {
                "lstm_5d_return": round(ctx.prediction.get(symbol, 0.0), 4),
                "finbert_sentiment": round(ctx.sentiment.get(symbol, 0.0), 3),
            },
            "fundamentals": _fund_dict(fund),
            "recent_headlines": [
                {
                    "title": h.title[:160],
                    "sentiment": h.sentiment_label,
                    "score": round(h.sentiment_score, 2),
                }
                for h in headlines
            ]
            or [{"title": "(no recent ticker-specific headlines)"}],
        }
        rows.append(dossier)
    return json.dumps(rows, indent=2)


def _tech_dict(tech: TechnicalSnapshot | None) -> dict:
    if tech is None:
        return {}
    raw = {
        "rsi_14": round(tech.rsi_14, 1) if tech.rsi_14 is not None else None,
        "macd_histogram": round(tech.macd_histogram, 3)
        if tech.macd_histogram is not None
        else None,
        "return_5d": round(tech.return_5d, 4) if tech.return_5d is not None else None,
        "return_20d": round(tech.return_20d, 4) if tech.return_20d is not None else None,
        "return_60d": round(tech.return_60d, 4) if tech.return_60d is not None else None,
    }
    return {k: v for k, v in raw.items() if v is not None}


def _fund_dict(fund: FundamentalsSnapshot | None) -> dict:
    if fund is None:
        return {}
    raw = {
        "pe_ratio": fund.pe_ratio,
        "forward_pe": fund.forward_pe,
        "eps": fund.eps,
        "dividend_yield": fund.dividend_yield,
        "beta": fund.beta,
        "industry": fund.industry,
        "as_of": fund.as_of,
    }
    return {k: v for k, v in raw.items() if v is not None}
