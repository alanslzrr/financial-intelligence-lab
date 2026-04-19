"""http endpoints for the opportunity scout.

the router maps service exceptions to http status codes:
    ValueError                 -> 400 (new scout) / 404 (read endpoints)
    PermissionError            -> 403
    OpportunityLLMUnavailable  -> 503 (only on POST questions)

endpoints:
    - GET  /opportunities/meta/universe    sectors + research universe size
    - POST /opportunities/scout            run the screener end-to-end
    - GET  /opportunities/scout            list recent runs for the user
    - GET  /opportunities/scout/{run_id}   fetch a previous run
    - GET  /opportunities/{id}             fetch a single opportunity
    - POST /opportunities/{id}/questions   ask a scoped question
    - GET  /opportunities/{id}/questions   list the scoped chat history

the /meta endpoint is intentionally cheap so the frontend setup panel
can populate the sector dropdown without triggering a real scout.
"""
from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.middleware.dependencies import get_current_active_user, get_db
from app.models.user import User
from app.schemas.opportunity import (
    AskOpportunityRequest,
    OpportunityOut,
    OpportunityQuestionOut,
    ScoutRequest,
    ScoutRunResponse,
)
from app.services.opportunity.reviewer import OpportunityLLMUnavailable
from app.services.opportunity.universe import UniverseResolver
from app.services.opportunity_service import OpportunityScoutService


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/opportunities", tags=["Opportunity Scout"])


@router.get("/meta/universe")
def get_universe_meta(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> dict:
    """returns the sectors and ticker count of the research universe.

    the frontend uses this to populate the setup panel without issuing a
    real scout call. we keep it lightweight: just the list of sector
    names and the size of the sp52 universe.
    """
    resolver = UniverseResolver(db)
    tickers = resolver.list_sp52()
    sectors = resolver.list_sectors()
    return {
        "sp52_size": len(tickers),
        "sp52_tickers": tickers,
        "sectors": sectors,
    }


@router.post("/scout", response_model=ScoutRunResponse)
def run_scout(
    request: ScoutRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ScoutRunResponse:
    """runs the scout end-to-end and returns the ranked shortlist.

    this is the expensive endpoint: it reads price history for the whole
    universe, calls prediction/sentiment per ticker and asks openai for
    reasoning on the shortlist. the response carries a frozen snapshot
    that every follow-up endpoint can rely on.
    """
    service = OpportunityScoutService(db)
    try:
        return service.run_scout(user_id=current_user.id, request=request)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    except Exception as exc:
        logger.exception("opportunity scout run failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="opportunity scout failed; check server logs for details",
        ) from exc


@router.get("/scout", response_model=list[ScoutRunResponse])
def list_runs(
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[ScoutRunResponse]:
    service = OpportunityScoutService(db)
    return service.list_runs(user_id=current_user.id, limit=limit)


@router.get("/scout/{run_id}", response_model=ScoutRunResponse)
def get_run(
    run_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ScoutRunResponse:
    service = OpportunityScoutService(db)
    try:
        return service.get_run(run_id=run_id, user_id=current_user.id)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc


@router.get("/{opportunity_id}", response_model=OpportunityOut)
def get_opportunity(
    opportunity_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> OpportunityOut:
    service = OpportunityScoutService(db)
    try:
        return service.get_opportunity(
            opportunity_id=opportunity_id, user_id=current_user.id
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc


@router.post(
    "/{opportunity_id}/questions", response_model=OpportunityQuestionOut
)
def ask_question(
    opportunity_id: UUID,
    payload: AskOpportunityRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> OpportunityQuestionOut:
    service = OpportunityScoutService(db)
    try:
        return service.ask_question(
            opportunity_id=opportunity_id,
            user_id=current_user.id,
            request=payload,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except OpportunityLLMUnavailable as exc:
        # openai is down / misconfigured / returned empty. we refuse to
        # fake a canned reply, so we surface it as 503 and the frontend
        # shows an error toast. the question is NOT persisted.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get(
    "/{opportunity_id}/questions", response_model=list[OpportunityQuestionOut]
)
def list_questions(
    opportunity_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[OpportunityQuestionOut]:
    service = OpportunityScoutService(db)
    try:
        return service.list_questions(
            opportunity_id=opportunity_id, user_id=current_user.id
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
