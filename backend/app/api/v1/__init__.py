"""
api v1 - all application endpoints

this package holds every router for api version 1:
- auth: authentication (register, login, logout)
- users: user management
- portfolios: portfolio management
- operations: buy/sell operations
- market: market data and asset catalog
- analysis: ai-powered analysis (legacy, kept for history)
- opportunities: opportunity scout (screener + scoped chat)
- sentiment: news sentiment analysis
- prediction: price prediction
- rebalancing: portfolio rebalancing
- volatility: visual volatility regime
- tasks: async task tracking (celery)
"""
from fastapi import APIRouter

from app.api.v1.auth.router import router as auth_router
from app.api.v1.users.router import router as users_router
from app.api.v1.portfolios.router import router as portfolios_router
from app.api.v1.operations.router import router as operations_router
from app.api.v1.market.router import router as market_router
from app.api.v1.analysis.router import router as analysis_router
from app.api.v1.opportunities.router import router as opportunities_router

# ai module routers
from app.api.v1.sentiment.router import router as sentiment_router
from app.api.v1.prediction.router import router as prediction_router
from app.api.v1.rebalancing.router import router as rebalancing_router
from app.api.v1.volatility.router import router as volatility_router
from app.api.v1.ablation.router import router as ablation_router
from app.api.v1.tasks.router import router as tasks_router


# main router that groups all sub-routers
api_router = APIRouter(prefix="/api/v1")

# register sub-routers
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(portfolios_router)
api_router.include_router(operations_router)
api_router.include_router(market_router)
api_router.include_router(analysis_router)
api_router.include_router(opportunities_router)

# register ai module routers
api_router.include_router(sentiment_router, prefix="/sentiment", tags=["sentiment"])
api_router.include_router(prediction_router, prefix="/prediction", tags=["prediction"])
api_router.include_router(rebalancing_router, prefix="/rebalancing", tags=["rebalancing"])
api_router.include_router(volatility_router, prefix="/volatility", tags=["volatility"])
api_router.include_router(ablation_router, prefix="/ablation", tags=["ablation"])
api_router.include_router(tasks_router, prefix="/tasks", tags=["tasks"])

__all__ = ["api_router"]
