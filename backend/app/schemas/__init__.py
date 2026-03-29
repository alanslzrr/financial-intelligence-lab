"""
pydantic schemas for request/response validation

we use these schemas for input validation, output serialization
and automatic openapi documentation

modules:
- auth.py: registration, login, tokens
- user.py: user profile
- portfolio.py: portfolios and positions
- operation.py: buy/sell operations
- market.py: market data
- analysis.py: ai analysis
"""
# auth schemas
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    TokenResponse,
    RefreshTokenRequest,
    PasswordReset,
    EmailVerification
)

# user schemas
from app.schemas.user import (
    UserProfileData,
    UserResponse,
    UserProfileResponse,
    UserUpdate,
    PasswordChange
)

# portfolio schemas
from app.schemas.portfolio import (
    PortfolioCreate,
    PortfolioUpdate,
    PortfolioAssetResponse,
    PortfolioResponse,
    PortfolioDetailResponse
)

# operation schemas
from app.schemas.operation import (
    OperationCreate,
    OperationUpdate,
    OperationResponse,
    OperationFilter
)

# market schemas
from app.schemas.market import (
    AssetInfo,
    PricePoint,
    CurrentPriceResponse,
    HistoricalPriceResponse,
    AssetSearchResult
)

# analysis schemas
from app.schemas.analysis import (
    TechnicalIndicators,
    AnalysisRequest,
    AnalysisResponse,
    AnalysisRequestStatus
)

__all__ = [
    # Auth
    "UserRegister",
    "UserLogin",
    "TokenResponse",
    "RefreshTokenRequest",
    "PasswordReset",
    "EmailVerification",
    # User
    "UserProfileData",
    "UserResponse",
    "UserProfileResponse",
    "UserUpdate",
    "PasswordChange",
    # Portfolio
    "PortfolioCreate",
    "PortfolioUpdate",
    "PortfolioAssetResponse",
    "PortfolioResponse",
    "PortfolioDetailResponse",
    # Operation
    "OperationCreate",
    "OperationUpdate",
    "OperationResponse",
    "OperationFilter",
    # Market
    "AssetInfo",
    "PricePoint",
    "CurrentPriceResponse",
    "HistoricalPriceResponse",
    "AssetSearchResult",
    # Analysis
    "TechnicalIndicators",
    "AnalysisRequest",
    "AnalysisResponse",
    "AnalysisRequestStatus",
]
