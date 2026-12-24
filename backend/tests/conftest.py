"""
Shared fixtures for the backend test suite.

The suite needs no network, database server, GPU or API key:

- settings are forced to test values before the application is imported, and
  every provider key is blanked so a local config/.env cannot leak in;
- each test gets its own in-memory SQLite database;
- outgoing Python sockets are blocked, and a test that tries to open one fails.
"""
from __future__ import annotations

import os
import socket
from datetime import date

os.environ.update(
    {
        # never reachable on purpose: a code path that ignores the injected
        # session fails instead of touching a real database.
        "DATABASE_URL": "postgresql://unused:unused@127.0.0.1:1/unused",
        "SECRET_KEY": "test-secret-key-not-used-outside-the-test-suite",
        "ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
        "REFRESH_TOKEN_EXPIRE_DAYS": "7",
        "ENVIRONMENT": "testing",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    }
)
for _name in [
    name
    for name in os.environ
    if name.startswith(("OPTIMIZATION_", "PREDICTION_"))
    or name in {"RESOURCES_ROOT", "ML_MODELS_ROOT"}
]:
    del os.environ[_name]

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from passlib.context import CryptContext
from sqlalchemy import create_engine, event
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateColumn

from app.core.config import settings

PROVIDER_KEYS = (
    "ALPHA_VANTAGE_API_KEY",
    "OPENAI_API_KEY",
    "FINNHUB_API_KEY",
    "FRED_API_KEY",
    "TWELVE_DATA_API_KEY",
)
# empty environment variables are ignored by the settings class, so the keys
# are cleared on the instance, before any client reads them.
for _key in PROVIDER_KEYS:
    setattr(settings, _key, "")

import app.models  # noqa: F401  (registers every table on the metadata)
from app.clients.market_data_provider import MarketDataProvider
from app.clients.openai_client import OpenAIClient
from app.core.database import Base
from app.core.security import password_hasher
from app.middleware.dependencies import get_db
from app.models.asset import Asset, AssetPrice, AssetType
from main import app as fastapi_app
from tests.helpers import (
    Account,
    StubLanguageModel,
    create_account,
    make_ohlcv,
    operation_payload,
)


# ---------------------------------------------------------------------------
# PostgreSQL column types and defaults on SQLite
# ---------------------------------------------------------------------------


@compiles(JSONB, "sqlite")
def _jsonb_on_sqlite(element, compiler, **kw):
    return "JSON"


@compiles(UUID, "sqlite")
def _uuid_on_sqlite(element, compiler, **kw):
    return "CHAR(32)"


@compiles(CreateColumn, "sqlite")
def _column_on_sqlite(element, compiler, **kw):
    ddl = compiler.visit_create_column(element, **kw)
    if ddl is None:
        return None
    # the models also define a Python-side default for every uuid key
    return ddl.replace(" DEFAULT gen_random_uuid()", "").replace(
        " DEFAULT now()", " DEFAULT CURRENT_TIMESTAMP"
    )


# ---------------------------------------------------------------------------
# isolation
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    """Fail any test that opens an outgoing connection, even if the caller hides the error."""
    attempts: list[str] = []

    def refuse(target):
        attempts.append(str(target))
        raise OSError(f"network access is disabled in tests: {target}")

    monkeypatch.setattr(socket.socket, "connect", lambda self, address: refuse(address))
    monkeypatch.setattr(socket.socket, "connect_ex", lambda self, address: refuse(address))
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *args, **kwargs: refuse(host))
    yield
    assert not attempts, f"unexpected network access: {attempts}"


@pytest.fixture(autouse=True)
def reset_provider_state():
    """The market data provider is a process-wide singleton with a circuit breaker."""
    yield
    MarketDataProvider._instance = None
    MarketDataProvider._av_failed_at = 0
    MarketDataProvider._td_failed_at = 0


@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch):
    """Lowest bcrypt cost: the production cost factor is asserted in test_security.py."""
    monkeypatch.setattr(
        password_hasher, "pwd_context", CryptContext(schemes=["bcrypt"], bcrypt__rounds=4)
    )


# ---------------------------------------------------------------------------
# database and API client
# ---------------------------------------------------------------------------


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enforce_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autocommit=False, autoflush=False)
    engine.dispose()


@pytest.fixture
def db(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def client(session_factory):
    def _get_test_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    fastapi_app.dependency_overrides[get_db] = _get_test_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def alice(db) -> Account:
    return create_account(db, "alice@example.com")


@pytest.fixture
def bob(db) -> Account:
    return create_account(db, "bob@example.com")


@pytest.fixture
def make_portfolio(client):
    """Create a portfolio through the API and buy the given {symbol: (quantity, price)}."""

    def _make(account: Account, name: str = "Core", positions: dict | None = None) -> str:
        response = client.post("/api/v1/portfolios/", json={"name": name}, headers=account.headers)
        assert response.status_code == 201, response.text
        portfolio_id = response.json()["id"]
        for symbol, (quantity, price) in (positions or {}).items():
            response = client.post(
                "/api/v1/operations/",
                json=operation_payload(portfolio_id, symbol, quantity=quantity, price=price),
                headers=account.headers,
            )
            assert response.status_code == 201, response.text
        return portfolio_id

    return _make


@pytest.fixture
def seed_prices(db):
    """Store a year of rising daily prices that end today, so no provider is needed."""

    def _seed(*symbols: str) -> dict[str, pd.DataFrame]:
        frames = {}
        for number, symbol in enumerate(symbols):
            frame = make_ohlcv(seed=number, end=date.today(), drift=0.002)
            db.add(Asset(symbol=symbol, name=symbol, asset_type=AssetType.STOCK, currency="USD"))
            db.flush()
            db.add_all(
                AssetPrice(
                    asset_symbol=symbol,
                    timestamp=row.Index.to_pydatetime(),
                    open_price=round(row.open, 4),
                    high_price=round(row.high, 4),
                    low_price=round(row.low, 4),
                    close_price=round(row.close, 4),
                    volume=row.volume,
                )
                for row in frame.itertuples()
            )
            frames[symbol] = frame
        db.commit()
        return frames

    return _seed


# ---------------------------------------------------------------------------
# language model stub
# ---------------------------------------------------------------------------


@pytest.fixture
def stub_model(monkeypatch) -> StubLanguageModel:
    """Route every OpenAIClient created by the application to one stub."""
    stub = StubLanguageModel()
    monkeypatch.setattr(OpenAIClient, "is_available", lambda self: stub.is_available())
    monkeypatch.setattr(OpenAIClient, "generate_structured", lambda self, **kw: stub.generate_structured(**kw))
    monkeypatch.setattr(
        OpenAIClient, "generate_analysis", lambda self, prompt, **kw: stub.generate_analysis(prompt, **kw)
    )
    return stub


@pytest.fixture
def ohlcv() -> pd.DataFrame:
    return make_ohlcv()
