"""
ai analysis endpoints

we expose endpoints to:
- generate asset analysis
- generate portfolio analysis
- get analysis history
- invalidate cache
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID

from app.middleware.dependencies import get_db, get_current_active_user
from app.models.user import User
from app.services.analysis_service import AnalysisService
from app.schemas.analysis import (
    AnalysisRequest,
    AnalysisResponse,
    AnalysisRequestStatus
)


router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.post("/asset/{symbol}", response_model=AnalysisResponse)
def generate_asset_analysis(
    symbol: str,
    force_regenerate: bool = False,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    generates an ai analysis for a specific asset

    the analysis includes:
    - interpretation of technical indicators (rsi, macd, moving averages)
    - trend identification
    - support/resistance levels
    - volatility assessment

    we cache the result for 24 hours to save api costs.
    use force_regenerate=true to skip the cache.

    important: this analysis is purely descriptive and does not
    constitute financial advice. we always include disclaimers.

    raises 404 if there is not enough data for the asset
    raises 500 if generation fails (invalid api key, rate limit, etc)
    """
    service = AnalysisService(db)

    analysis = service.generate_asset_analysis(
        user_id=current_user.id,
        symbol=symbol,
        force_regenerate=force_regenerate
    )

    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                f"no se pudo generar analisis para {symbol}. "
                "verifica que openai api key este configurada y que haya "
                "suficientes datos historicos del activo"
            )
        )

    # FIX: removed cached=analysis.cached (field does not exist on the Analysis model)
    # FIX: added disclaimer required by the AnalysisResponse schema
    return AnalysisResponse(
        id=analysis.id,
        portfolio_id=analysis.portfolio_id,
        asset_symbol=analysis.asset_symbol,
        analysis_type=analysis.analysis_type,
        analysis_text=analysis.analysis_text,
        technical_indicators=analysis.technical_indicators,
        generated_at=analysis.generated_at,
        expires_at=analysis.expires_at,
        disclaimer="Este análisis es generado por IA y no constituye asesoramiento financiero."
    )


@router.post("/portfolio/{portfolio_id}", response_model=AnalysisResponse)
def generate_portfolio_analysis(
    portfolio_id: UUID,
    force_regenerate: bool = False,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    generates an ai analysis for a complete portfolio

    the analysis includes:
    - diversification evaluation
    - main positions analysis
    - overall portfolio performance
    - risk balance

    we cache the result for 24 hours.

    important: this analysis is descriptive and does not
    constitute investment advice.

    raises 404 if the portfolio does not exist or does not belong to the user
    raises 500 if generation fails
    """
    # check portfolio ownership
    from app.repositories.portfolio import PortfolioRepository

    portfolio_repo = PortfolioRepository(db)
    portfolio = portfolio_repo.get_by_id(portfolio_id)

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"portfolio {portfolio_id} no encontrado"
        )

    if portfolio.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="no tienes permiso para acceder a este portfolio"
        )

    # generate analysis
    service = AnalysisService(db)

    analysis = service.generate_portfolio_analysis(
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        force_regenerate=force_regenerate
    )

    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "no se pudo generar analisis del portfolio. "
                "verifica que openai api key este configurada y que "
                "el portfolio tenga posiciones activas"
            )
        )

    return AnalysisResponse(
        id=analysis.id,
        portfolio_id=analysis.portfolio_id,
        asset_symbol=analysis.asset_symbol,
        analysis_type=analysis.analysis_type,
        analysis_text=analysis.analysis_text,
        technical_indicators=analysis.technical_indicators,
        generated_at=analysis.generated_at,
        expires_at=analysis.expires_at,
        disclaimer="Este análisis es generado por IA y no constituye asesoramiento financiero."
    )


@router.get("/history", response_model=List[AnalysisResponse])
def get_analysis_history(
    portfolio_id: Optional[UUID] = None,
    asset_symbol: Optional[str] = None,
    limit: int = 10,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    gets the history of generated analyses

    we can filter by portfolio or specific asset.
    returns up to 50 results sorted by date descending.
    """
    if limit > 50:
        limit = 50

    service = AnalysisService(db)

    try:
        analyses = service.get_analysis_history(
            user_id=current_user.id,
            portfolio_id=portfolio_id,
            asset_symbol=asset_symbol,
            limit=limit
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return [
        AnalysisResponse(
            id=analysis.id,
            portfolio_id=analysis.portfolio_id,
            asset_symbol=analysis.asset_symbol,
            analysis_type=analysis.analysis_type,
            analysis_text=analysis.analysis_text,
            technical_indicators=analysis.technical_indicators,
            generated_at=analysis.generated_at,
            expires_at=analysis.expires_at,
            disclaimer="Este análisis es generado por IA y no constituye asesoramiento financiero."
        )
        for analysis in analyses
    ]


@router.delete("/cache/portfolio/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
def invalidate_portfolio_cache(
    portfolio_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    invalidates the analysis cache for a portfolio

    useful when we make significant changes to the portfolio
    (big buy/sell) and want to regenerate the analysis
    """
    # check ownership
    from app.repositories.portfolio import PortfolioRepository

    portfolio_repo = PortfolioRepository(db)
    portfolio = portfolio_repo.get_by_id(portfolio_id)

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"portfolio {portfolio_id} no encontrado"
        )

    if portfolio.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="no tienes permiso para acceder a este portfolio"
        )

    # invalidate cache
    service = AnalysisService(db)
    service.invalidate_cache(portfolio_id=portfolio_id, user_id=current_user.id)


@router.delete("/cache/asset/{symbol}", status_code=status.HTTP_204_NO_CONTENT)
def invalidate_asset_cache(
    symbol: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    invalidates the analysis cache for an asset

    useful when there are significant events that require
    regenerating the analysis (earnings, major news, etc)
    """
    service = AnalysisService(db)
    service.invalidate_cache(asset_symbol=symbol.upper(), user_id=current_user.id)
