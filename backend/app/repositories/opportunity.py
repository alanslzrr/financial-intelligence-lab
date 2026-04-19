"""persistence for opportunity scout runs, items and scoped questions.

the repositories are thin; the heavy lifting happens in the service.
we keep them here so the service never touches the session directly and
the tests can swap in a fake repository if they want.
"""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.models.opportunity import (
    OpportunityItem,
    OpportunityQuestion,
    OpportunityScoutRun,
)
from app.repositories.base import BaseRepository


class OpportunityScoutRepository(BaseRepository[OpportunityScoutRun]):
    """crud for scout runs, plus a couple of read helpers the ui needs."""

    def __init__(self, db: Session) -> None:
        super().__init__(OpportunityScoutRun, db)

    def get_with_items(self, run_id: UUID) -> Optional[OpportunityScoutRun]:
        """fetches a run and eager-loads its opportunities in rank order."""
        return (
            self.db.query(OpportunityScoutRun)
            .options(joinedload(OpportunityScoutRun.opportunities))
            .filter(OpportunityScoutRun.id == run_id)
            .first()
        )

    def list_for_user(
        self, user_id: UUID, *, limit: int = 20
    ) -> list[OpportunityScoutRun]:
        return (
            self.db.query(OpportunityScoutRun)
            .filter(OpportunityScoutRun.user_id == user_id)
            .order_by(OpportunityScoutRun.created_at.desc())
            .limit(limit)
            .all()
        )


class OpportunityItemRepository(BaseRepository[OpportunityItem]):
    """crud + read helpers for shortlist items.

    `get_with_run` is the one everyone uses: the run is joined eagerly so
    the ownership check in the service can read `item.run.user_id`
    without a second round-trip.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(OpportunityItem, db)

    def get_with_run(self, opportunity_id: UUID) -> Optional[OpportunityItem]:
        return (
            self.db.query(OpportunityItem)
            .options(joinedload(OpportunityItem.run))
            .filter(OpportunityItem.id == opportunity_id)
            .first()
        )

    def list_for_run(self, run_id: UUID) -> list[OpportunityItem]:
        return (
            self.db.query(OpportunityItem)
            .filter(OpportunityItem.run_id == run_id)
            .order_by(OpportunityItem.rank.asc())
            .all()
        )


class OpportunityQuestionRepository(BaseRepository[OpportunityQuestion]):
    """scoped chat history for one opportunity.

    we only store successful turns — if the llm fails the service lets
    the exception bubble up instead of writing a placeholder answer.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(OpportunityQuestion, db)

    def list_for_opportunity(
        self, opportunity_id: UUID, *, limit: int = 50
    ) -> list[OpportunityQuestion]:
        return (
            self.db.query(OpportunityQuestion)
            .filter(OpportunityQuestion.opportunity_id == opportunity_id)
            .order_by(OpportunityQuestion.created_at.asc())
            .limit(limit)
            .all()
        )
