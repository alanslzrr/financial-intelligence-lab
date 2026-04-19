"""llm layer for the opportunity scout.

two responsibilities:

    1. review_shortlist(): take the deterministic shortlist and ask
       openai to produce short prose per opportunity plus a one-paragraph
       run summary. the llm never changes ranking, adds tickers, edits
       scores, or writes the drivers / risks — those come from the
       scorer. on failure the prose fields stay empty and the ui shows
       a "Deterministic rationale" state.

    2. answer(): reply to a scoped chat message about a single
       opportunity, using only the frozen snapshot and the run context.
       the rule is strict: if openai is unreachable or returns empty
       text, we raise OpportunityLLMUnavailable and the router maps it
       to a 503. we never invent a canned reply.
"""

import json
import logging
from dataclasses import dataclass
from typing import Optional

from app.clients.openai_client import OpenAIClient
from app.schemas.opportunity import OpportunityReasoning
from app.services.opportunity.scoring import OpportunityCandidate


logger = logging.getLogger(__name__)


class OpportunityLLMUnavailable(RuntimeError):
    """raised when the llm cannot answer and we refuse to fake a reply.

    the product rule is strict: no canned chat responses. if openai is
    not reachable or returns empty text, we surface the error so the
    frontend can show a toast and the user decides whether to retry.
    """


# keep the prompts short but specific. the json schema fields match the
# OpportunityReasoning pydantic model so the parser can map them directly.
REVIEWER_SYSTEM = (
    "You are a disciplined equity analyst. You review a pre-filtered "
    "shortlist produced by a deterministic screener. You may ONLY write "
    "short prose fields; you must not change ranks, add tickers, write "
    "driver / risk bullet points, or claim access to data that is not in "
    "the snapshot. Every sentence must be grounded in the numbers you "
    "receive. Respond with valid JSON."
)


REVIEWER_USER_TEMPLATE = """Risk profile: {risk_profile}
Signals active: {signals}
Run summary so far: {run_headline}

Shortlist candidates (already ranked, highest score first):
{candidates_block}

Task:
Write one object per ticker with the fields below. Keep each field short
(1-2 sentences). If a field has no supporting data in the snapshot, set
it to an empty string. Do not produce bullet lists; drivers and risks are
already computed deterministically and are not your job.

Fields per ticker:
    - headline (under 12 words, no hype)
    - overview (1-2 sentences, what this opportunity is about)
    - why_ranked_here (why the model placed it at this rank)
    - risk_caveats (main risk the user should know about)
    - invalidation (what single observation would flip the thesis)

Also write one top-level `summary` field with a single paragraph that
describes what the shortlist looks like overall.

Return JSON with this shape:
{{
  "summary": "...",
  "items": [
    {{
      "ticker": "AAA",
      "headline": "...",
      "overview": "...",
      "why_ranked_here": "...",
      "risk_caveats": "...",
      "invalidation": "..."
    }}
  ]
}}

Only use tickers from the candidate list. Do not invent new ones.
"""


QNA_SYSTEM = (
    "You are an equity analyst answering questions about ONE specific "
    "opportunity from a frozen snapshot. Rules: do not claim live data, "
    "do not analyze tickers that are not in the provided context, do not "
    "change the ranking, do not give financial advice. If the question is "
    "out of scope, say so and suggest what you can answer instead. Keep "
    "answers under 140 words."
)


QNA_USER_TEMPLATE = """Risk profile: {risk_profile}
Signals active: {signals}

Focus opportunity:
{focus_block}

Other opportunities from the same run (for comparison questions only):
{peers_block}

User question:
{question}
"""


@dataclass
class ReviewedShortlist:
    items_by_symbol: dict[str, OpportunityReasoning]
    summary: str | None
    llm_status: str  # "ok" or "unavailable"


class OpportunityLLMReviewer:
    """calls openai over the shortlist and produces structured reasoning.

    we send a compact json-friendly payload per ticker instead of the
    full snapshot to keep prompts short. the full snapshot is still
    persisted on the item so the qna path can read from it.
    """

    def __init__(self, openai_client: OpenAIClient | None = None) -> None:
        self.openai_client = openai_client or OpenAIClient()

    def review_shortlist(
        self,
        *,
        risk_profile_label: str,
        active_signals: list[str],
        candidates: list[OpportunityCandidate],
        run_headline: str,
    ) -> ReviewedShortlist:
        # deterministic fallback first. if the llm responds we will merge
        # its prose into this; if it does not, we keep the fallback.
        fallback = self._fallback_reasoning(candidates)

        if not self.openai_client.is_available() or not candidates:
            return ReviewedShortlist(
                items_by_symbol=fallback,
                summary=None,
                llm_status="unavailable" if not self.openai_client.is_available() else "ok",
            )

        payload = _build_candidates_block(candidates)
        user_prompt = REVIEWER_USER_TEMPLATE.format(
            risk_profile=risk_profile_label,
            signals=", ".join(active_signals) or "none",
            run_headline=run_headline,
            candidates_block=payload,
        )

        parsed = self.openai_client.generate_structured(
            system=REVIEWER_SYSTEM,
            user=user_prompt,
            max_output_tokens=3500,
            timeout_seconds=30.0,
        )

        if parsed is None:
            return ReviewedShortlist(
                items_by_symbol=fallback,
                summary=None,
                llm_status="unavailable",
            )

        items_by_symbol = dict(fallback)  # start from fallback so no ticker is lost
        raw_items = parsed.get("items") if isinstance(parsed, dict) else None
        if isinstance(raw_items, list):
            candidate_symbols = {c.features.symbol for c in candidates}
            for entry in raw_items:
                if not isinstance(entry, dict):
                    continue
                ticker = str(entry.get("ticker", "")).upper()
                if ticker not in candidate_symbols:
                    continue
                items_by_symbol[ticker] = _merge_reasoning(
                    base=items_by_symbol.get(ticker),
                    llm_payload=entry,
                    active_signals=active_signals,
                )

        summary_text = None
        if isinstance(parsed.get("summary"), str):
            summary_text = parsed["summary"].strip() or None

        return ReviewedShortlist(
            items_by_symbol=items_by_symbol,
            summary=summary_text,
            llm_status="ok",
        )

    # ---- fallback helpers ----------------------------------------------
    def _fallback_reasoning(
        self, candidates: list[OpportunityCandidate]
    ) -> dict[str, OpportunityReasoning]:
        """when the llm is unavailable we only carry the data that was
        already computed deterministically (drivers, risks, signals used).
        we do not invent prose — empty fields are left empty so the ui
        can show a proper "AI reasoning unavailable" state instead of a
        canned sentence.
        """
        out: dict[str, OpportunityReasoning] = {}
        for cand in candidates:
            out[cand.features.symbol] = OpportunityReasoning(
                drivers=list(cand.drivers),
                risks=list(cand.risks),
                signals_used=list(cand.signals_used),
            )
        return out


# ---------------------------------------------------------------------------
# qna
# ---------------------------------------------------------------------------


@dataclass
class AnsweredQuestion:
    """successful qna turn. on failure we raise instead of returning this."""

    answer: str


class OpportunityQnAService:
    """answers one scoped question about an opportunity.

    `focus` is the selected opportunity item (already persisted). `peers`
    is the other opportunities from the same run, useful for comparison
    questions like "why is this higher than GILD from this run".

    if openai is unreachable or returns empty text, we raise
    OpportunityLLMUnavailable; the service does not persist the question
    and the router maps it to a 503. we never invent a reply.
    """

    def __init__(self, openai_client: OpenAIClient | None = None) -> None:
        self.openai_client = openai_client or OpenAIClient()

    def answer(
        self,
        *,
        question: str,
        risk_profile_label: str,
        active_signals: list[str],
        focus_payload: dict,
        peers_payload: list[dict],
    ) -> AnsweredQuestion:
        if not self.openai_client.is_available():
            raise OpportunityLLMUnavailable(
                "AI assistant is not configured on the server."
            )

        user_prompt = QNA_USER_TEMPLATE.format(
            risk_profile=risk_profile_label,
            signals=", ".join(active_signals) or "none",
            focus_block=json.dumps(focus_payload, indent=2, default=str),
            peers_block=json.dumps(peers_payload, indent=2, default=str),
            question=question.strip(),
        )

        answer_text = self.openai_client.generate_analysis(
            prompt=user_prompt,
            system_override=QNA_SYSTEM,
            max_completion_tokens=600,
        )
        if not answer_text or not answer_text.strip():
            raise OpportunityLLMUnavailable(
                "AI assistant could not produce an answer; try again in a moment."
            )

        return AnsweredQuestion(answer=answer_text.strip())


# ---------------------------------------------------------------------------
# plumbing
# ---------------------------------------------------------------------------


def _build_candidates_block(
    candidates: list[OpportunityCandidate],
) -> str:
    """compact json representation of the shortlist for the llm prompt.

    we trim aggressively: ticker + decision + a handful of numbers that
    matter for the narrative (momentum, forecast, risk, valuation, news
    tone). drivers/risks are NOT sent — the scorer owns them and we do
    not want the model rewriting them.
    """
    payload = []
    # shortlist is already capped at 10 upstream, but keep a belt-and-braces
    # limit so the prompt never surprises us.
    for cand in candidates[:10]:
        feat = cand.features
        payload.append(
            {
                "ticker": feat.symbol,
                "sector": feat.sector,
                "decision": cand.decision.value,
                "score": round(cand.opportunity_score, 3),
                "return_20d": _round(feat.return_20d, 3),
                "return_60d": _round(feat.return_60d, 3),
                "rsi_14": _round(feat.rsi_14, 1),
                "max_drawdown": _round(feat.max_drawdown, 3),
                "predicted_return_5d": _round(feat.predicted_return_5d, 4),
                "sentiment_label": feat.sentiment_label,
                "pe_ratio": _round(feat.pe_ratio, 1),
                "degraded": feat.degraded,
            }
        )
    return json.dumps(payload, indent=2)


def _round(value: float | None, ndigits: int) -> float | None:
    return round(value, ndigits) if value is not None else None


def _merge_reasoning(
    *,
    base: OpportunityReasoning | None,
    llm_payload: dict,
    active_signals: list[str],
) -> OpportunityReasoning:
    """fold llm prose into the deterministic fallback.

    only the prose fields (headline, overview, why_ranked_here,
    risk_caveats, invalidation) come from the llm. drivers, risks and
    signals_used always carry over from the deterministic base so the
    ui keeps data-grounded bullet points even if the model misbehaves.
    the other per-signal theses (technical_thesis, etc.) are set to None
    because the prompt no longer asks for them.
    """
    base = base or OpportunityReasoning()

    def _text(field: str) -> Optional[str]:
        value = llm_payload.get(field)
        if not isinstance(value, str):
            return None
        cleaned = value.strip()
        return cleaned or None

    # drivers and risks stay deterministic. the llm prompt does not even
    # ask for them anymore; we preserve whatever the scorer produced.
    return OpportunityReasoning(
        headline=_text("headline") or base.headline,
        overview=_text("overview"),
        technical_thesis=None,
        fundamental_thesis=None,
        prediction_signal=None,
        sentiment_context=None,
        risk_caveats=_text("risk_caveats"),
        why_ranked_here=_text("why_ranked_here"),
        invalidation=_text("invalidation"),
        drivers=list(base.drivers),
        risks=list(base.risks),
        signals_used=list(base.signals_used or active_signals),
    )


