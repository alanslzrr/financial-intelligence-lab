"""
analysis repository

this handles ai-generated analyses and their caching
"""
from typing import Optional
from uuid import UUID
from datetime import datetime
from sqlalchemy.orm import Session

from app.repositories.base import BaseRepository
from app.models.analysis import Analysis, AnalysisRequest, AnalysisType, AnalysisStatus


class AnalysisRepository(BaseRepository[Analysis]):
    """repository for ai analyses"""

    def __init__(self, db: Session):
        super().__init__(Analysis, db)

    def get_cached_analysis(self, portfolio_id: Optional[UUID] = None,
                           asset_symbol: Optional[str] = None,
                           analysis_type: Optional[AnalysisType] = None,
                           user_id: Optional[UUID] = None) -> Optional[Analysis]:
        """
        get a valid cached analysis that hasnt expired

        we added the analysis_type parameter to filter the cache correctly
        without it we were returning the wrong analysis type

        args:
            portfolio_id: portfolio id (for portfolio analyses)
            asset_symbol: asset symbol (for asset analyses)
            analysis_type: type of analysis
            user_id: owner of the cached analysis

        returns:
            valid analysis if found in cache
        """
        query = self.db.query(Analysis).filter(
            Analysis.expires_at > datetime.utcnow()
        )

        if portfolio_id:
            query = query.filter(Analysis.portfolio_id == portfolio_id)
        if asset_symbol:
            query = query.filter(Analysis.asset_symbol == asset_symbol.upper())
        if analysis_type:
            query = query.filter(Analysis.analysis_type == analysis_type)
        if user_id:
            query = query.filter(Analysis.user_id == user_id)

        return query.first()

    def invalidate_cache(self, portfolio_id: UUID) -> int:
        """
        invalidate cached analyses for a portfolio

        we call this when the portfolio positions change

        args:
            portfolio_id: portfolio id

        returns:
            number of deleted analyses
        """
        count = self.db.query(Analysis).filter(
            Analysis.portfolio_id == portfolio_id
        ).delete()
        self.db.commit()
        return count

    def create_request(self, user_id: UUID, analysis_type: AnalysisType,
                      portfolio_id: Optional[UUID] = None,
                      asset_symbol: Optional[str] = None) -> AnalysisRequest:
        """
        create an analysis request record

        args:
            user_id: requesting user
            analysis_type: type of analysis
            portfolio_id: portfolio id (optional)
            asset_symbol: asset symbol (optional)

        returns:
            created request
        """
        request = AnalysisRequest(
            user_id=user_id,
            analysis_type=analysis_type,
            portfolio_id=portfolio_id,
            asset_symbol=asset_symbol.upper() if asset_symbol else None,
            status=AnalysisStatus.PENDING
        )
        self.db.add(request)
        self.db.commit()
        self.db.refresh(request)
        return request

    def update_request_status(self, request_id: UUID, status: AnalysisStatus,
                             analysis_id: Optional[UUID] = None,
                             error_message: Optional[str] = None) -> Optional[AnalysisRequest]:
        """
        update the status of an analysis request

        args:
            request_id: request id
            status: new status
            analysis_id: generated analysis id (if completed)
            error_message: error message (if failed)

        returns:
            updated request
        """
        request = self.db.query(AnalysisRequest).filter(
            AnalysisRequest.id == request_id
        ).first()

        if request:
            request.status = status
            if analysis_id:
                request.analysis_id = analysis_id
            if error_message:
                request.error_message = error_message
            if status in [AnalysisStatus.COMPLETED, AnalysisStatus.FAILED]:
                request.completed_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(request)

        return request

    def get_by_portfolio(self, portfolio_id: UUID, limit: int = 10,
                         user_id: Optional[UUID] = None) -> list[Analysis]:
        """
        get recent analyses for a portfolio

        args:
            portfolio_id: portfolio id
            limit: max number of results

        returns:
            list of analyses ordered by date descending
        """
        query = self.db.query(Analysis).filter(
            Analysis.portfolio_id == portfolio_id
        )
        if user_id:
            query = query.filter(Analysis.user_id == user_id)
        return query.order_by(Analysis.generated_at.desc()).limit(limit).all()

    def get_by_asset(self, asset_symbol: str, limit: int = 10,
                     user_id: Optional[UUID] = None) -> list[Analysis]:
        """
        get recent analyses for an asset

        args:
            asset_symbol: asset symbol
            limit: max number of results

        returns:
            list of analyses ordered by date descending
        """
        query = self.db.query(Analysis).filter(
            Analysis.asset_symbol == asset_symbol.upper()
        )
        if user_id:
            query = query.filter(Analysis.user_id == user_id)
        return query.order_by(Analysis.generated_at.desc()).limit(limit).all()
