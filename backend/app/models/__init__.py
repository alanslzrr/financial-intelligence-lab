"""
domain models (orm)

this package holds all the sqlalchemy models that represent our business entities

structure:
- user.py: users, profiles and sessions
- portfolio.py: portfolios and asset positions
- operation.py: buy/sell operations
- asset.py: asset catalog and prices
- analysis.py: ai generated analyses

all models inherit from base (sqlalchemy declarative_base) and we migrate them with alembic
"""
from app.models.user import User, UserProfile, UserSession
from app.models.portfolio import Portfolio, PortfolioAsset
from app.models.operation import Operation, OperationType
from app.models.asset import Asset, AssetPrice, AssetType
from app.models.analysis import Analysis, AnalysisRequest, AnalysisType, AnalysisStatus

# ai models
from app.models.sentiment_score import SentimentScore
from app.models.prediction import Prediction
from app.models.rebalancing_recommendation import RebalancingRecommendation
from app.models.task_tracking import TaskTracking
from app.models.opportunity import (
    OpportunityScoutRun,
    OpportunityItem,
    OpportunityQuestion,
    RiskProfile,
    UniverseKind,
    OpportunityDecision,
)

__all__ = [
    # user
    "User",
    "UserProfile",
    "UserSession",
    # portfolio
    "Portfolio",
    "PortfolioAsset",
    # operation
    "Operation",
    "OperationType",
    # asset
    "Asset",
    "AssetPrice",
    "AssetType",
    # analysis
    "Analysis",
    "AnalysisRequest",
    "AnalysisType",
    "AnalysisStatus",
    # ai module
    "SentimentScore",
    "Prediction",
    "RebalancingRecommendation",
    "TaskTracking",
    # opportunity scout
    "OpportunityScoutRun",
    "OpportunityItem",
    "OpportunityQuestion",
    "RiskProfile",
    "UniverseKind",
    "OpportunityDecision",
]
