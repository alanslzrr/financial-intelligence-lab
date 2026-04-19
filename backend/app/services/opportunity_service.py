"""opportunity scout orchestrator.

this is the top-level service the router talks to. it owns the flow:

    1. resolve the universe (UniverseResolver)
    2. build per-ticker snapshots (OpportunityFeatureBuilder)
    3. score and rank the universe (OpportunityScorer)
    4. freeze the ranking + shortlist
    5. ask the llm for reasoning on the shortlist (OpportunityLLMReviewer)
    6. persist the run + items
    7. hand a pydantic response back to the router

no network calls live in this file; we delegate each step to its own
module. the service handles the glue and the database write.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.opportunity import (
    OpportunityDecision,
    OpportunityItem,
    OpportunityQuestion,
    OpportunityScoutRun,
    RiskProfile,
)
from app.repositories.opportunity import (
    OpportunityItemRepository,
    OpportunityQuestionRepository,
    OpportunityScoutRepository,
)
from app.schemas.opportunity import (
    AskOpportunityRequest,
    OpportunityOut,
    OpportunityQuestionOut,
    OpportunityReasoning,
    ScoreBreakdown,
    ScoutRequest,
    ScoutRunResponse,
    ScoutRunSummary,
    TickerSnapshot,
)
from app.services.opportunity.features import OpportunityFeatureBuilder, TickerFeatures
from app.services.opportunity.reviewer import (
    OpportunityLLMReviewer,
    OpportunityQnAService,
)
from app.services.opportunity.scoring import (
    OpportunityCandidate,
    OpportunityScorer,
)
from app.services.opportunity.universe import UniverseResolver


logger = logging.getLogger(__name__)


# label we display for each risk profile in prompts/ui.
RISK_PROFILE_LABELS: dict[RiskProfile, str] = {
    RiskProfile.CONSERVATIVE: "Conservative (defensive, penalizes risk)",
    RiskProfile.MODERATE: "Moderate (balanced across signals)",
    RiskProfile.AGGRESSIVE: "Aggressive (momentum and prediction focused)",
}


class OpportunityScoutService:
    """top-level service for the opportunity scout domain.

    the router only talks to this class. every public method takes the
    user_id and either returns a pydantic response or raises one of
    ValueError / PermissionError / OpportunityLLMUnavailable so the
    router can map them to the right http status.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.run_repo = OpportunityScoutRepository(db)
        self.item_repo = OpportunityItemRepository(db)
        self.question_repo = OpportunityQuestionRepository(db)

    # -------------------------------------------------------------------
    # run a scout
    # -------------------------------------------------------------------
    def run_scout(self, *, user_id: UUID, request: ScoutRequest) -> ScoutRunResponse:
        # 1. resolve the universe first so we fail fast on bad input
        resolver = UniverseResolver(self.db)
        universe = resolver.resolve(
            kind=request.universe_kind,
            sector=request.sector,
            portfolio_id=request.portfolio_id,
            tickers=request.tickers,
            user_id=user_id,
        )

        # 2. build per-ticker features
        builder = OpportunityFeatureBuilder(
            self.db,
            use_prediction=request.use_prediction,
            use_sentiment=request.use_sentiment,
            use_fundamentals=request.use_fundamentals,
            use_news=request.use_news,
        )
        feature_sets = builder.build_all(universe.tickers)

        # 3. score and rank
        scorer = OpportunityScorer(
            request.risk_profile,
            use_sentiment=request.use_sentiment,
            use_prediction=request.use_prediction,
            use_fundamentals=request.use_fundamentals,
            use_news=request.use_news,
        )
        ranked = scorer.score_universe(feature_sets)
        shortlist = scorer.pick_shortlist(ranked)

        # 4. coverage metrics
        dropped = sum(1 for f in feature_sets if f.dropped)
        degraded = sum(1 for f in feature_sets if not f.dropped and f.degraded)
        oldest_as_of = _oldest_as_of(feature_sets)

        active_signals = _active_signal_list(request)

        # 5. llm reasoning
        reviewer = OpportunityLLMReviewer()
        reviewed = reviewer.review_shortlist(
            risk_profile_label=RISK_PROFILE_LABELS[request.risk_profile],
            active_signals=active_signals,
            candidates=shortlist,
            run_headline=_run_headline(universe.label, request.risk_profile, shortlist),
        )

        # 6. persist the run and all items
        run_row = OpportunityScoutRun(
            user_id=user_id,
            portfolio_id=universe.portfolio_id,
            universe_kind=request.universe_kind,
            universe_label=universe.label,
            risk_profile=request.risk_profile,
            use_sentiment=int(request.use_sentiment),
            use_prediction=int(request.use_prediction),
            use_fundamentals=int(request.use_fundamentals),
            use_news=int(request.use_news),
            universe_size=len(universe.tickers),
            evaluated_count=len(ranked),
            shortlist_count=len(shortlist),
            degraded_count=degraded,
            excluded_count=dropped,
            data_as_of=oldest_as_of,
            llm_status=reviewed.llm_status,
            universe_snapshot=[s.upper() for s in universe.tickers],
            ranking_snapshot=[_ranking_row(c) for c in ranked],
            summary_text=reviewed.summary,
        )
        self.db.add(run_row)
        self.db.flush()  # we need the id before inserting items

        # when the shortlist reviewer was not available we apply a small,
        # uniform penalty to each candidate's confidence. the effect is
        # narrative: we know the numbers, we just have less prose around
        # them. we do not want this to invalidate the deterministic score.
        llm_penalty = 0.10 if reviewed.llm_status == "unavailable" else 0.0

        for idx, candidate in enumerate(shortlist, start=1):
            reasoning = reviewed.items_by_symbol.get(
                candidate.features.symbol,
                OpportunityReasoning(signals_used=list(active_signals)),
            )
            adjusted_confidence = max(
                0.0, min(1.0, float(candidate.confidence) - llm_penalty)
            )
            item = OpportunityItem(
                run_id=run_row.id,
                rank=idx,
                symbol=candidate.features.symbol,
                sector=candidate.features.sector,
                decision=candidate.decision,
                confidence=adjusted_confidence,
                opportunity_score=float(candidate.opportunity_score),
                technical_score=float(candidate.technical),
                prediction_score=float(candidate.prediction),
                sentiment_score=float(candidate.sentiment),
                fundamental_score=float(candidate.fundamental),
                news_score=float(candidate.news),
                risk_score=float(candidate.risk),
                freshness_penalty=float(candidate.freshness_penalty),
                profile_adjustment=float(candidate.profile_adjustment),
                expected_return_proxy=candidate.features.predicted_return_5d,
                snapshot=candidate.features.to_snapshot_dict(),
                llm_reasoning=reasoning.model_dump(mode="json"),
            )
            self.db.add(item)

        self.db.commit()
        self.db.refresh(run_row)

        # 7. build the response (re-fetch items so we carry their ids)
        items = self.item_repo.list_for_run(run_row.id)
        return _build_run_response(run_row, items)

    # -------------------------------------------------------------------
    # read endpoints
    # -------------------------------------------------------------------
    def get_run(self, *, run_id: UUID, user_id: UUID) -> ScoutRunResponse:
        run = self.run_repo.get_with_items(run_id)
        if run is None:
            raise ValueError(f"scout run {run_id} not found")
        if run.user_id != user_id:
            raise PermissionError("scout run does not belong to the current user")
        items = sorted(run.opportunities, key=lambda item: item.rank)
        return _build_run_response(run, items)

    def list_runs(self, *, user_id: UUID, limit: int = 20) -> list[ScoutRunResponse]:
        runs = self.run_repo.list_for_user(user_id, limit=limit)
        responses: list[ScoutRunResponse] = []
        for run in runs:
            items = self.item_repo.list_for_run(run.id)
            responses.append(_build_run_response(run, items))
        return responses

    def get_opportunity(
        self, *, opportunity_id: UUID, user_id: UUID
    ) -> OpportunityOut:
        item = self.item_repo.get_with_run(opportunity_id)
        if item is None:
            raise ValueError(f"opportunity {opportunity_id} not found")
        if item.run.user_id != user_id:
            raise PermissionError("opportunity does not belong to the current user")
        return _to_opportunity_out(item)

    # -------------------------------------------------------------------
    # scoped question
    # -------------------------------------------------------------------
    def ask_question(
        self,
        *,
        opportunity_id: UUID,
        user_id: UUID,
        request: AskOpportunityRequest,
    ) -> OpportunityQuestionOut:
        item = self.item_repo.get_with_run(opportunity_id)
        if item is None:
            raise ValueError(f"opportunity {opportunity_id} not found")
        if item.run.user_id != user_id:
            raise PermissionError("opportunity does not belong to the current user")

        peers = [
            peer for peer in self.item_repo.list_for_run(item.run_id)
            if peer.id != item.id
        ]
        focus_payload = _qna_payload(item)
        peers_payload = [_qna_payload(peer, slim=True) for peer in peers]

        run = item.run
        active_signals = _active_signal_list_from_run(run)

        qna = OpportunityQnAService()
        # if openai fails, qna.answer raises OpportunityLLMUnavailable; we
        # let it propagate. the router turns it into a 503 and the
        # frontend shows an error toast. we do not persist the question
        # so retries are clean.
        answered = qna.answer(
            question=request.question,
            risk_profile_label=RISK_PROFILE_LABELS[run.risk_profile],
            active_signals=active_signals,
            focus_payload=focus_payload,
            peers_payload=peers_payload,
        )

        stored = OpportunityQuestion(
            opportunity_id=item.id,
            user_id=user_id,
            question=request.question.strip(),
            answer=answered.answer,
            llm_status="ok",
        )
        self.db.add(stored)
        self.db.commit()
        self.db.refresh(stored)
        return _to_question_out(stored)

    def list_questions(
        self, *, opportunity_id: UUID, user_id: UUID
    ) -> list[OpportunityQuestionOut]:
        item = self.item_repo.get_with_run(opportunity_id)
        if item is None:
            raise ValueError(f"opportunity {opportunity_id} not found")
        if item.run.user_id != user_id:
            raise PermissionError("opportunity does not belong to the current user")

        rows = self.question_repo.list_for_opportunity(opportunity_id)
        return [_to_question_out(row) for row in rows]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _active_signal_list(request: ScoutRequest) -> list[str]:
    active = ["technical", "risk"]  # these are always on
    if request.use_prediction:
        active.append("prediction")
    if request.use_sentiment:
        active.append("sentiment")
    if request.use_fundamentals:
        active.append("fundamentals")
    if request.use_news:
        active.append("news")
    return active


def _active_signal_list_from_run(run: OpportunityScoutRun) -> list[str]:
    # we reuse the same labels on the qna path so the prompt stays consistent
    active = ["technical", "risk"]
    if run.use_prediction:
        active.append("prediction")
    if run.use_sentiment:
        active.append("sentiment")
    if run.use_fundamentals:
        active.append("fundamentals")
    if run.use_news:
        active.append("news")
    return active


def _run_headline(
    universe_label: str,
    profile: RiskProfile,
    shortlist: list[OpportunityCandidate],
) -> str:
    """tiny one-liner the llm gets as extra context on the run."""
    buys = sum(1 for c in shortlist if c.decision == OpportunityDecision.BUY_CANDIDATE)
    watches = sum(1 for c in shortlist if c.decision == OpportunityDecision.WATCH)
    return (
        f"{universe_label} | profile={profile.value} | "
        f"shortlist={len(shortlist)} (buys={buys}, watches={watches})"
    )


def _oldest_as_of(feature_sets: list[TickerFeatures]) -> Optional[datetime]:
    """oldest observation date across every usable ticker.

    we keep this as a datetime on the model so alembic stays happy, but
    we only ever read the date portion — timezone is irrelevant here.
    """
    dates = [f.as_of for f in feature_sets if f.as_of is not None]
    if not dates:
        return None
    oldest = min(dates)
    return datetime(oldest.year, oldest.month, oldest.day)


def _ranking_row(cand: OpportunityCandidate) -> dict:
    """compact entry we stash under OpportunityScoutRun.ranking_snapshot.

    the full universe ranking is useful for follow-up questions like
    "why is X not on the shortlist". we do not materialize every ticker
    as an OpportunityItem, but we still remember where it landed.
    """
    return {
        "symbol": cand.features.symbol,
        "sector": cand.features.sector,
        "opportunity_score": round(cand.opportunity_score, 3),
        "decision": cand.decision.value,
        "confidence": round(cand.confidence, 3),
        "degraded": bool(cand.features.degraded),
    }


def _qna_payload(item: OpportunityItem, *, slim: bool = False) -> dict:
    snapshot = dict(item.snapshot or {})
    reasoning = dict(item.llm_reasoning or {})
    payload = {
        "symbol": item.symbol,
        "sector": item.sector,
        "decision": item.decision.value,
        "confidence": item.confidence,
        "opportunity_score": item.opportunity_score,
        "scores": {
            "technical": item.technical_score,
            "prediction": item.prediction_score,
            "sentiment": item.sentiment_score,
            "fundamental": item.fundamental_score,
            "news": item.news_score,
            "risk": item.risk_score,
            "freshness_penalty": item.freshness_penalty,
            "profile_adjustment": item.profile_adjustment,
        },
        "drivers": reasoning.get("drivers") or [],
        "risks": reasoning.get("risks") or [],
    }
    if slim:
        # peers only need the bare minimum for comparison questions
        payload["snapshot"] = {
            "current_price": snapshot.get("current_price"),
            "return_20d": snapshot.get("return_20d"),
            "sentiment_score": snapshot.get("sentiment_score"),
            "predicted_return_5d": snapshot.get("predicted_return_5d"),
        }
    else:
        payload["snapshot"] = snapshot
        payload["reasoning"] = {
            "headline": reasoning.get("headline"),
            "overview": reasoning.get("overview"),
            "technical_thesis": reasoning.get("technical_thesis"),
            "fundamental_thesis": reasoning.get("fundamental_thesis"),
            "prediction_signal": reasoning.get("prediction_signal"),
            "sentiment_context": reasoning.get("sentiment_context"),
            "risk_caveats": reasoning.get("risk_caveats"),
            "why_ranked_here": reasoning.get("why_ranked_here"),
            "invalidation": reasoning.get("invalidation"),
        }
    return payload


def _build_run_response(
    run: OpportunityScoutRun, items: list[OpportunityItem]
) -> ScoutRunResponse:
    # format as a plain YYYY-MM-DD string — the ui renders it verbatim.
    # serializing a naive datetime and parsing it on the browser used to
    # shift the date by one day in UTC-negative timezones.
    data_as_of_iso: Optional[str] = None
    if run.data_as_of is not None:
        data_as_of_iso = run.data_as_of.date().isoformat()

    summary = ScoutRunSummary(
        universe_kind=run.universe_kind,
        universe_label=run.universe_label,
        risk_profile=run.risk_profile,
        use_sentiment=bool(run.use_sentiment),
        use_prediction=bool(run.use_prediction),
        use_fundamentals=bool(run.use_fundamentals),
        use_news=bool(run.use_news),
        universe_size=int(run.universe_size),
        evaluated_count=int(run.evaluated_count),
        shortlist_count=int(run.shortlist_count),
        degraded_count=int(run.degraded_count),
        excluded_count=int(run.excluded_count),
        data_as_of=data_as_of_iso,
        llm_status=("unavailable" if run.llm_status == "unavailable" else "ok"),
        summary_text=run.summary_text,
    )

    return ScoutRunResponse(
        id=run.id,
        user_id=run.user_id,
        portfolio_id=run.portfolio_id,
        created_at=run.created_at,
        summary=summary,
        opportunities=[_to_opportunity_out(item) for item in items],
    )


def _to_opportunity_out(item: OpportunityItem) -> OpportunityOut:
    reasoning_data = dict(item.llm_reasoning or {})
    reasoning = OpportunityReasoning(**reasoning_data) if reasoning_data else OpportunityReasoning()

    snapshot_data = dict(item.snapshot or {})
    snapshot = TickerSnapshot(**_pick_snapshot_fields(snapshot_data, item.symbol))

    scores = ScoreBreakdown(
        technical=item.technical_score,
        prediction=item.prediction_score,
        sentiment=item.sentiment_score,
        fundamental=item.fundamental_score,
        news=item.news_score,
        risk=item.risk_score,
        freshness_penalty=item.freshness_penalty,
        profile_adjustment=item.profile_adjustment,
    )

    return OpportunityOut(
        id=item.id,
        run_id=item.run_id,
        rank=item.rank,
        symbol=item.symbol,
        sector=item.sector,
        decision=item.decision,
        confidence=item.confidence,
        opportunity_score=item.opportunity_score,
        expected_return_proxy=item.expected_return_proxy,
        scores=scores,
        snapshot=snapshot,
        reasoning=reasoning,
        created_at=item.created_at,
    )


def _pick_snapshot_fields(snapshot: dict, symbol: str) -> dict:
    """whitelist the fields we expose in TickerSnapshot.

    the json blob may carry extra columns over time; we avoid pydantic
    validation errors by only passing what the schema declares.
    """
    allowed = {
        "symbol",
        "sector",
        "as_of",
        "current_price",
        "return_5d",
        "return_20d",
        "return_60d",
        "rsi_14",
        "macd",
        "macd_signal",
        "macd_histogram",
        "volatility_annualized",
        "max_drawdown",
        "sharpe_annualized",
        "beta",
        "predicted_return_5d",
        "prediction_confidence",
        "prediction_source",
        "sentiment_score",
        "sentiment_label",
        "sentiment_source",
        "news_count",
        "headlines",
        "pe_ratio",
        "forward_pe",
        "eps",
        "dividend_yield",
        "market_cap",
        "data_coverage_days",
        "freshness_days",
    }
    picked = {k: v for k, v in snapshot.items() if k in allowed}
    picked.setdefault("symbol", symbol)
    return picked


def _to_question_out(row: OpportunityQuestion) -> OpportunityQuestionOut:
    return OpportunityQuestionOut(
        id=row.id,
        opportunity_id=row.opportunity_id,
        question=row.question,
        answer=row.answer,
        llm_status=("unavailable" if row.llm_status == "unavailable" else "ok"),
        created_at=row.created_at,
    )
