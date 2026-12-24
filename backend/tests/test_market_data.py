"""Market data: provider order, circuit breaker and the price cache in the database."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

import app.repositories.asset as asset_repository
import app.services.market_service as market_module
from app.clients.market_data_provider import CIRCUIT_BREAKER_COOLDOWN, MarketDataProvider
from app.models.asset import Asset, AssetPrice, AssetType
from app.services.market_service import MarketDataService

API = "/api/v1/market"


class FakeProvider:
    """One upstream API: answers with fixed data or raises, and counts the calls."""

    def __init__(self, price: float = 0.0, history: list[dict] | None = None, error: str | None = None) -> None:
        self.price = price
        self.history = history or []
        self.error = error
        self.calls = 0

    def _answer(self, value):
        self.calls += 1
        if self.error:
            raise RuntimeError(self.error)
        return value

    def get_quote(self, symbol: str) -> dict | None:
        today = market_module.datetime.utcnow().strftime("%Y-%m-%d")
        quote = {"symbol": symbol, "price": self.price, "volume": 1000, "timestamp": today}
        return self._answer(quote if self.price else None)

    def get_daily_prices(self, symbol: str, outputsize: str = "compact") -> list[dict]:
        return self._answer(self.history)

    def search_symbol(self, keywords: str) -> list[dict]:
        return self._answer([])


@pytest.fixture
def providers(monkeypatch):
    """Install the primary and secondary upstream APIs."""

    def _install(primary: FakeProvider, secondary: FakeProvider | None = None) -> MarketDataProvider:
        provider = MarketDataProvider()
        monkeypatch.setattr(provider, "_av", primary)
        monkeypatch.setattr(provider, "_td", secondary)
        return provider

    return _install


@pytest.fixture
def freeze(monkeypatch):
    """Fix the clock used by the market service and its repository."""

    def _freeze(moment: datetime) -> None:
        class FrozenDatetime(datetime):
            @classmethod
            def utcnow(cls):
                return moment

        monkeypatch.setattr(market_module, "datetime", FrozenDatetime)
        monkeypatch.setattr(asset_repository, "datetime", FrozenDatetime)

    return _freeze


def daily_history(last: datetime, days: int) -> list[dict]:
    return [
        {
            "date": (last - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0 + offset,
            "volume": 1000,
        }
        for offset in range(days)
    ]


def test_secondary_provider_answers_when_the_primary_has_no_quote(providers):
    provider = providers(FakeProvider(), FakeProvider(price=42.0))

    assert provider.get_quote("AAPL")["price"] == 42.0


def test_rate_limited_provider_is_skipped_until_the_cooldown_ends(providers):
    primary, secondary = FakeProvider(error="API rate limit reached"), FakeProvider(price=42.0)
    provider = providers(primary, secondary)

    assert [provider.get_quote("AAPL")["price"] for _ in range(3)] == [42.0] * 3
    assert (primary.calls, secondary.calls) == (1, 3)

    MarketDataProvider._av_failed_at -= CIRCUIT_BREAKER_COOLDOWN
    provider.get_quote("AAPL")
    assert primary.calls == 2


def test_other_errors_do_not_open_the_circuit(providers):
    primary = FakeProvider(error="invalid symbol")
    provider = providers(primary)

    assert provider.get_quote("AAPL") is None
    assert provider.get_quote("AAPL") is None
    assert primary.calls == 2


def test_history_is_stored_and_reused(db, providers):
    upstream = FakeProvider(history=daily_history(datetime.utcnow(), days=60))
    providers(upstream)
    db.add(Asset(symbol="AAPL", name="Apple", asset_type=AssetType.STOCK, currency="USD"))
    db.commit()
    service = MarketDataService(db)

    first = service.get_historical_prices("aapl", days=30)
    second = service.get_historical_prices("AAPL", days=30)

    assert upstream.calls == 1
    assert first == second
    dates = [row["date"] for row in first]
    assert dates == sorted(dates)
    assert first[-1]["close"] == 100.0


@pytest.mark.parametrize("upstream", [FakeProvider(), FakeProvider(error="timeout")], ids=["no data", "error"])
def test_stored_prices_are_served_when_the_provider_fails(db, providers, upstream):
    providers(upstream)
    db.add(Asset(symbol="AAPL", name="Apple", asset_type=AssetType.STOCK, currency="USD"))
    db.flush()
    db.add(
        AssetPrice(
            asset_symbol="AAPL",
            timestamp=datetime.utcnow() - timedelta(days=3),
            open_price=1,
            high_price=1,
            low_price=1,
            close_price=99,
            volume=1,
        )
    )
    db.commit()

    assert [row["close"] for row in MarketDataService(db).get_historical_prices("AAPL", days=100)] == [99.0]


CACHE_AGE = "price rows keep the trading date and not the fetch time, so the 4 hour limit starts at 00:00 UTC"


@pytest.mark.xfail(strict=True, reason=CACHE_AGE)
def test_second_quote_within_four_hours_uses_the_cache(db, providers, freeze):
    freeze(datetime(2024, 6, 12, 15, 0))
    upstream = FakeProvider(price=42.0)
    providers(upstream)
    service = MarketDataService(db)

    assert service.get_current_price("AAPL") == service.get_current_price("AAPL") == 42
    assert upstream.calls == 1


@pytest.mark.xfail(strict=True, reason=CACHE_AGE)
def test_quote_stored_after_midnight_does_not_replace_the_history(db, providers, freeze):
    now = datetime(2024, 6, 12, 2, 0)
    freeze(now)
    providers(FakeProvider(price=42.0, history=daily_history(now, days=90)))
    service = MarketDataService(db)
    service.get_current_price("AAPL")

    assert len(service.get_historical_prices("AAPL", days=100)) == 90


def test_search_uses_the_local_catalog_first(client, db):
    db.add(Asset(symbol="AAPL", name="Apple Inc.", asset_type=AssetType.STOCK, currency="USD"))
    db.add(Asset(symbol="APLE", name="Apple Hospitality", asset_type=AssetType.STOCK, currency="USD", is_active=False))
    db.commit()

    found = client.get(f"{API}/assets/search", params={"q": "apple"}).json()

    assert [asset["symbol"] for asset in found] == ["AAPL"]


def test_public_endpoints_without_providers(client):
    assert client.get(f"{API}/assets/search", params={"q": "apple"}).json() == []
    assert client.get(f"{API}/assets/AAPL").status_code == 404
    assert client.get(f"{API}/prices/AAPL/current").status_code == 404


def test_database_health_reports_a_failure(client, monkeypatch):
    def unreachable():
        raise ConnectionError("connection refused")

    monkeypatch.setattr("app.core.database.session.SessionLocal", unreachable)

    assert client.get("/health").json()["status"] == "healthy"
    assert client.get("/health/db").json()["database"] == "disconnected"

