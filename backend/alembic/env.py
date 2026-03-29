"""
alembic configuration for database migrations.

this file configures alembic to:
1. load all our orm models automatically
2. use database_url from our config (settings.py)
3. support autogenerate for migrations
"""
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# import our config and declarative base
import sys
import os

# add parent directory to path so we can import app
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.core.config import settings
from app.core.database import Base

# import all models so alembic can detect them
# this is critical for autogenerate to work
from app.models import (
    User, UserProfile, UserSession,
    Portfolio, PortfolioAsset,
    Operation,
    Asset, AssetPrice,
    Analysis, AnalysisRequest,
    FinancialEvent, SentimentScore, Prediction,
    RebalancingRecommendation, DocumentExtraction, TaskTracking,
)

# this is the alembic config object which gives us
# access to the values in the .ini file
config = context.config

# override sqlalchemy.url with our config
# this lets us use database_url from settings.py
config.set_main_option('sqlalchemy.url', settings.DATABASE_URL)

# set up python logging from the config file
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# metadata from our models for autogenerate
# base.metadata holds all models that inherit from base
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """run migrations in offline mode.

    we configure the context with just a url and no engine.
    by skipping the engine creation we dont even need a dbapi available.
    calls to context.execute() here emit the given string to the script output.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """run migrations in online mode.

    here we need to create an engine and associate a connection with the context.
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
