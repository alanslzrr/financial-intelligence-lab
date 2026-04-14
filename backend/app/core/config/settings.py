"""
app configuration using pydantic settings.
we load all env variables and config values here.
"""
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


REPO_ROOT = Path(__file__).resolve().parents[4]
CONFIG_ENV = REPO_ROOT / "config" / ".env"


class Settings(BaseSettings):
    """
    app config loaded from environment variables.

    we store all sensitive config in config/.env and load it here.
    this gives us typed and safe access to config across the whole app.
    """
    
    # database config
    DATABASE_URL: str  # postgresql connection string: postgresql://user:pass@host:port/dbname
    DB_POOL_SIZE: int = 5  # number of connections to keep in the pool
    DB_MAX_OVERFLOW: int = 10  # max extra connections beyond pool_size
    
    # security config (for jwt auth)
    SECRET_KEY: str  # secret key for signing jwt tokens - keep this private
    ALGORITHM: str = "HS256"  # jwt encoding algorithm (hs256 is standard)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30  # how long access tokens last
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7  # how long refresh tokens last
    
    # external apis
    ALPHA_VANTAGE_API_KEY: str = ""  # api key for market data (alpha vantage)
    OPENAI_API_KEY: str = ""  # api key for ai analysis (openai)
    FINNHUB_API_KEY: str = ""  # api key for news and sentiment (finnhub)
    # FRED_API_KEY is consumed by notebooks/00_data_ingestion.ipynb during

    # and the backend without pydantic-settings rejecting unknown keys.
    FRED_API_KEY: str = ""
    TWELVE_DATA_API_KEY: str = ""  # api key for market data fallback (twelve data)

    @property
    def alpha_vantage_api_key(self) -> str:
        """returns the alpha vantage api key (may be empty)."""
        return self.ALPHA_VANTAGE_API_KEY

    @property
    def openai_api_key(self) -> str:
        """returns the openai api key (may be empty)."""
        return self.OPENAI_API_KEY

    # redis / celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # ml config
    ML_MODELS_PATH: str = "./ml_models"
    ML_DEFAULT_LOOKBACK: int = 60  # lookback days for lstm
    ML_DEFAULT_HORIZON: int = 5  # prediction days

    # data paths
    DATASETS_PATH: str = "./resources/datasets"

    # cors config (for frontend communication)
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:8000"  # allowed origins separated by commas

    # app config
    DEBUG: bool = False  # enable debug mode (more detailed logging)
    ENVIRONMENT: str = "development"  # current environment: development, production, testing
    
    model_config = SettingsConfigDict(
        # Single canonical backend env file. Using an absolute path makes config
        # loading independent of the current working directory while still
        # allowing real process env vars to override values in deployment.
        env_file=str(CONFIG_ENV),
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        case_sensitive=True,
    )
    
    @property
    def cors_origins(self) -> List[str]:
        """parses the cors origins string into a list for fastapi corsmiddleware."""
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]


# singleton instance - import this anywhere in the app
# usage: from app.core.config import settings
settings = Settings()

