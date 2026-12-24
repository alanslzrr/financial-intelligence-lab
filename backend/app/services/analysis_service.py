"""
ai analysis service

we coordinate analysis generation using openai and market data.
results are cached to save api costs.
"""
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from uuid import UUID
from sqlalchemy.orm import Session

from app.clients.openai_client import OpenAIClient
from app.services.market_service import MarketDataService
# FIX: added AnalysisType and AnalysisStatus to use enums instead of strings
# the old string values caused InvalidTextRepresentation errors in PostgreSQL
from app.models.analysis import Analysis, AnalysisRequest, AnalysisType, AnalysisStatus
from app.repositories.analysis import AnalysisRepository
from app.repositories.portfolio import PortfolioRepository
from app.ml.technical_indicators import TechnicalIndicators


logger = logging.getLogger(__name__)


class AnalysisService:
    """
    service for ai-powered analysis generation

    responsibilities:
    - generate analyses for individual assets
    - generate analyses for complete portfolios
    - cache results to reduce costs
    - track analysis requests
    """

    # cache time to live (in hours)
    CACHE_TTL_HOURS = 24

    def __init__(self, db: Session):
        """initializes the service with a database session"""
        self.db = db
        self.analysis_repo = AnalysisRepository(db)
        self.portfolio_repo = PortfolioRepository(db)
        self.market_service = MarketDataService(db)
        self.openai_client = OpenAIClient()

    def generate_asset_analysis(
        self,
        user_id: UUID,
        symbol: str,
        force_regenerate: bool = False
    ) -> Optional[Analysis]:
        """
        generates an analysis for a specific asset

        flow:
        1. we check the cache (unless force_regenerate)
        2. we get historical data for the asset
        3. we calculate technical indicators
        4. we generate the analysis with openai
        5. we save and return the result

        returns the analysis object or none if it fails
        """
        symbol = symbol.upper()

        # check if openai is available
        if not self.openai_client.is_available():
            logger.error("openai no disponible - api key no configurada")
            return None

        # look in cache unless force_regenerate
        if not force_regenerate:
            # FIX: added analysis_type=AnalysisType.ASSET to filter correctly
            cached = self.analysis_repo.get_cached_analysis(
                asset_symbol=symbol,
                analysis_type=AnalysisType.ASSET,
                user_id=user_id,
            )
            if cached:
                logger.info(f"usando analisis cacheado para {symbol}")
                return cached

        # create analysis request
        # FIX: added analysis_type and using AnalysisStatus.PENDING instead of "processing"
        request = AnalysisRequest(
            user_id=user_id,
            analysis_type=AnalysisType.ASSET,
            asset_symbol=symbol,
            portfolio_id=None,
            status=AnalysisStatus.PENDING
        )
        self.db.add(request)
        self.db.commit()

        try:
            # get historical data (last 100 days)
            logger.info(f"obteniendo datos historicos para {symbol}")
            price_history = self.market_service.get_historical_prices(symbol, days=100)

            if not price_history or len(price_history) < 30:
                logger.warning(f"insuficientes datos historicos para {symbol}")
                request.status = AnalysisStatus.FAILED
                self.db.commit()
                return None

            # the market service returns the oldest price first; the indicators and
            # the prompt expect the most recent one first
            price_history = sorted(price_history, key=lambda p: p["date"], reverse=True)

            # extract close prices for indicators
            close_prices = [p["close"] for p in price_history]

            # calculate technical indicators
            logger.info(f"calculando indicadores tecnicos para {symbol}")
            indicators = TechnicalIndicators.calculate_all_indicators(close_prices)

            # generate analysis with openai
            logger.info(f"generando analisis con ia para {symbol}")
            analysis_text = self.openai_client.generate_asset_analysis(
                symbol=symbol,
                indicators=indicators,
                price_history=price_history[:30]  # last 30 days for context
            )

            if not analysis_text:
                logger.error(f"fallo la generacion de analisis para {symbol}")
                request.status = AnalysisStatus.FAILED
                self.db.commit()
                return None

            # create analysis object
            expires_at = datetime.utcnow() + timedelta(hours=self.CACHE_TTL_HOURS)

            # FIX: removed cached=True (field does not exist on the model)
            # FIX: using AnalysisType.ASSET enum instead of "asset_technical"
            analysis = Analysis(
                user_id=user_id,
                portfolio_id=None,
                asset_symbol=symbol,
                analysis_type=AnalysisType.ASSET,
                analysis_text=analysis_text,
                technical_indicators=indicators,
                generated_at=datetime.utcnow(),
                expires_at=expires_at
            )

            self.db.add(analysis)

            # update request
            request.status = AnalysisStatus.COMPLETED

            self.db.commit()

            logger.info(f"analisis generado correctamente para {symbol}")
            return analysis

        except Exception as e:
            logger.error(f"error generando analisis para {symbol}: {e}")
            request.status = AnalysisStatus.FAILED
            self.db.commit()
            return None

    def generate_portfolio_analysis(
        self,
        user_id: UUID,
        portfolio_id: UUID,
        force_regenerate: bool = False
    ) -> Optional[Analysis]:
        """
        generates an analysis for a complete portfolio

        flow:
        1. we check the cache
        2. we get the portfolio with its positions
        3. we update asset prices
        4. we calculate indicators for each position
        5. we generate the analysis with openai
        6. we save and return the result

        returns the analysis object or none if it fails
        """
        # check if openai is available
        if not self.openai_client.is_available():
            logger.error("openai no disponible - api key no configurada")
            return None

        # look in cache
        if not force_regenerate:
            cached = self.analysis_repo.get_cached_analysis(
                portfolio_id=portfolio_id,
                analysis_type=AnalysisType.PORTFOLIO,
                user_id=user_id,
            )
            if cached:
                logger.info(f"usando analisis cacheado para portfolio {portfolio_id}")
                return cached

        # create analysis request
        request = AnalysisRequest(
            user_id=user_id,
            analysis_type=AnalysisType.PORTFOLIO,
            asset_symbol=None,
            portfolio_id=portfolio_id,
            status=AnalysisStatus.PENDING
        )
        self.db.add(request)
        self.db.commit()

        try:
            # get portfolio with positions
            portfolio = self.portfolio_repo.get_with_positions(portfolio_id)

            if not portfolio:
                logger.error(f"portfolio {portfolio_id} no encontrado")
                request.status = AnalysisStatus.FAILED
                self.db.commit()
                return None
            if portfolio.user_id != user_id:
                logger.warning("portfolio %s does not belong to user %s", portfolio_id, user_id)
                request.status = AnalysisStatus.FAILED
                self.db.commit()
                raise PermissionError("portfolio does not belong to the current user")

            # check there are positions
            if not portfolio.assets or len(portfolio.assets) == 0:
                logger.warning(f"portfolio {portfolio_id} no tiene posiciones")
                request.status = AnalysisStatus.FAILED
                self.db.commit()
                return None

            # update asset prices
            logger.info(f"actualizando precios para portfolio {portfolio_id}")
            self.market_service.update_portfolio_prices(portfolio_id)

            # refresh portfolio
            self.db.refresh(portfolio)

            # prepare portfolio data
            portfolio_data = {
                "name": portfolio.name,
                "total_value": float(portfolio.total_value),
                "total_cost": float(portfolio.total_cost),
                "gain_loss": float(portfolio.total_gain_loss),
                "gain_loss_percent": float(portfolio.total_gain_loss_percent)
            }

            # prepare position data
            positions = []
            for position in portfolio.assets:
                if position.quantity <= 0:
                    continue
                value = position.calculate_position_value()
                cost = position.quantity * position.average_price
                gain_loss = position.calculate_position_gain_loss()
                gain_loss_percent = position.calculate_position_gain_loss_percent()

                positions.append({
                    "symbol": position.asset_symbol,
                    "quantity": float(position.quantity),
                    "value": float(value),
                    "cost": float(cost),
                    "gain_loss": float(gain_loss),
                    "gain_loss_percent": float(gain_loss_percent)
                })

            # generate analysis with openai
            logger.info(f"generando analisis de portfolio {portfolio_id} con ia")
            analysis_text = self.openai_client.generate_portfolio_analysis(
                portfolio_data=portfolio_data,
                positions=positions
            )

            if not analysis_text:
                logger.error(f"fallo la generacion de analisis para portfolio {portfolio_id}")
                request.status = AnalysisStatus.FAILED
                self.db.commit()
                return None

            # create analysis object
            expires_at = datetime.utcnow() + timedelta(hours=self.CACHE_TTL_HOURS)

            analysis = Analysis(
                user_id=user_id,
                portfolio_id=portfolio_id,
                asset_symbol=None,
                analysis_type=AnalysisType.PORTFOLIO,
                analysis_text=analysis_text,
                technical_indicators={
                    "total_positions": len(positions),
                    "total_value": portfolio_data["total_value"],
                    "performance": portfolio_data["gain_loss_percent"]
                },
                generated_at=datetime.utcnow(),
                expires_at=expires_at
            )

            self.db.add(analysis)

            # update request
            request.status = AnalysisStatus.COMPLETED

            self.db.commit()

            logger.info(f"analisis de portfolio generado correctamente")
            return analysis

        except PermissionError:
            request.status = AnalysisStatus.FAILED
            self.db.commit()
            raise
        except Exception as e:
            logger.error(f"error generando analisis de portfolio {portfolio_id}: {e}")
            request.status = AnalysisStatus.FAILED
            self.db.commit()
            return None

    def get_analysis_history(
        self,
        user_id: UUID,
        portfolio_id: Optional[UUID] = None,
        asset_symbol: Optional[str] = None,
        limit: int = 10
    ) -> List[Analysis]:
        """
        gets the analysis history for a user

        we can filter by portfolio or asset.
        returns a list of analyses sorted by date descending.
        """
        if portfolio_id:
            portfolio = self.portfolio_repo.get_by_id(portfolio_id)
            if portfolio is None:
                raise ValueError(f"portfolio {portfolio_id} not found")
            if portfolio.user_id != user_id:
                raise PermissionError("portfolio does not belong to the current user")
            analyses = self.analysis_repo.get_by_portfolio(portfolio_id, limit, user_id=user_id)
        elif asset_symbol:
            analyses = self.analysis_repo.get_by_asset(asset_symbol.upper(), limit, user_id=user_id)
        else:
            analyses = self.db.query(Analysis)\
                .filter(Analysis.user_id == user_id)\
                .order_by(Analysis.generated_at.desc())\
                .limit(limit)\
                .all()

        return analyses

    def invalidate_cache(
        self,
        portfolio_id: Optional[UUID] = None,
        asset_symbol: Optional[str] = None,
        user_id: Optional[UUID] = None,
    ) -> int:
        """
        invalidates the analysis cache

        useful when there are significant changes that require
        regenerating analyses

        returns the number of analyses invalidated
        """
        count = 0

        if portfolio_id:
            analyses = self.analysis_repo.get_by_portfolio(portfolio_id, user_id=user_id)
            for analysis in analyses:
                analysis.expires_at = datetime.utcnow()
                count += 1

        if asset_symbol:
            analyses = self.analysis_repo.get_by_asset(asset_symbol.upper(), user_id=user_id)
            for analysis in analyses:
                analysis.expires_at = datetime.utcnow()
                count += 1

        self.db.commit()
        logger.info(f"invalidados {count} analisis del cache")

        return count
