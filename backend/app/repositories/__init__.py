"""
repository pattern package

we use the repository pattern to keep data access separate from business logic
this makes testing easier and lets us swap the database without breaking services

modules:
- base.py: generic repository with basic crud
- user.py: users, profiles and sessions
- portfolio.py: portfolios and positions
- operation.py: financial operations
- asset.py: assets and prices
- analysis.py: ai analysis
"""
from app.repositories.base import BaseRepository
from app.repositories.user import UserRepository
from app.repositories.portfolio import PortfolioRepository
from app.repositories.operation import OperationRepository
from app.repositories.asset import AssetRepository
from app.repositories.analysis import AnalysisRepository

__all__ = [
    "BaseRepository",
    "UserRepository",
    "PortfolioRepository",
    "OperationRepository",
    "AssetRepository",
    "AnalysisRepository",
]
