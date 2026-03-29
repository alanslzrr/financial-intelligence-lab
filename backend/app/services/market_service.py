from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy.orm import Session
import logging

from app.clients.market_data_provider import MarketDataProvider
from app.models.asset import Asset, AssetPrice
from app.repositories.asset import AssetRepository

logger = logging.getLogger(__name__)

# we map provider asset types to our internal types
# both alpha vantage and twelve data return slightly different strings
ASSET_TYPE_MAPPING = {
    "Equity": "STOCK",
    "Common Stock": "STOCK",
    "Stock": "STOCK",
    "ETF": "ETF",
    "Exchange Traded Fund": "ETF",
    "Cryptocurrency": "CRYPTO",
    "Digital Currency": "CRYPTO",
    "Mutual Fund": "STOCK",
    "Index": "STOCK",
    "Fund": "STOCK",
}

DEFAULT_ASSET_TYPE = "STOCK"


class MarketDataService:
    """service for market data management.

    uses MarketDataProvider which tries alpha vantage first, then twelve data.
    all responses are cached in the db so we minimize api calls.
    """

    def __init__(self, db: Session):
        self.db = db
        self.asset_repo = AssetRepository(db)
        self.provider = MarketDataProvider()

    def get_current_price(self, symbol: str) -> Optional[Decimal]:
        """gets the current price, using cache (4h) and provider fallback."""
        symbol = symbol.upper()
        quote = None

        asset = self.asset_repo.get_by_symbol(symbol)
        if not asset:
            logger.info(f"fetching quote for new symbol {symbol}")
            quote = self.provider.get_quote(symbol)

            if quote and quote.get("price", 0) > 0:
                asset = self.asset_repo.get_or_create(
                    symbol=symbol,
                    name=quote.get("symbol", symbol),
                    asset_type=DEFAULT_ASSET_TYPE,
                    currency="USD"
                )
                logger.info(f"asset {symbol} registered from quote")
            else:
                search_results = self.provider.search_symbol(symbol)
                if not search_results:
                    logger.error(f"symbol {symbol} not found")
                    return None

                match = search_results[0]
                asset = self.asset_repo.get_or_create(
                    symbol=symbol,
                    name=match.get("name", symbol),
                    asset_type=ASSET_TYPE_MAPPING.get(match.get("type", ""), DEFAULT_ASSET_TYPE),
                    currency=match.get("currency", "USD")
                )
                logger.info(f"asset {symbol} registered from search")
                quote = None

        # check cache
        cached_prices = self.asset_repo.get_historical_prices(symbol, days=1)
        if cached_prices:
            latest = cached_prices[-1]
            if self._is_price_fresh(latest.timestamp):
                logger.info(f"cached price for {symbol}: ${latest.close_price}")
                return latest.close_price

        # fetch from provider
        if quote is None:
            logger.info(f"fetching quote for {symbol}")
            try:
                quote = self.provider.get_quote(symbol)
            except Exception as e:
                logger.warning(f"provider failed for {symbol}: {e}")
                if cached_prices:
                    return cached_prices[-1].close_price
                return None

        if not quote or quote.get("price", 0) <= 0:
            logger.warning(f"no quote for {symbol}, using cache if available")
            if cached_prices:
                return cached_prices[-1].close_price
            return None

        try:
            price = Decimal(str(quote["price"]))
        except (ValueError, TypeError) as e:
            logger.error(f"error parsing price for {symbol}: {e}")
            return None

        self._save_price(
            symbol=symbol,
            price=price,
            open_price=Decimal(str(quote.get("open", "0"))),
            high=Decimal(str(quote.get("high", "0"))),
            low=Decimal(str(quote.get("low", "0"))),
            volume=int(float(quote.get("volume", 0))),
            date=quote.get("timestamp", datetime.utcnow().strftime("%Y-%m-%d"))
        )

        logger.info(f"price updated for {symbol}: ${price}")
        return price

    def get_historical_prices(self, symbol: str, days: int = 30) -> List[Dict[str, Any]]:
        """gets historical ohlcv with cache and provider fallback."""
        symbol = symbol.upper()

        asset = self.asset_repo.get_by_symbol(symbol)
        if not asset:
            search_results = self.provider.search_symbol(symbol)
            if not search_results:
                logger.error(f"symbol {symbol} not found")
                return []

            match = search_results[0]
            asset = self.asset_repo.get_or_create(
                symbol=symbol,
                name=match.get("name", symbol),
                asset_type=ASSET_TYPE_MAPPING.get(match.get("type", ""), DEFAULT_ASSET_TYPE),
                currency=match.get("currency", "USD")
            )
            logger.info(f"asset {symbol} registered automatically")

        cached_prices = self.asset_repo.get_historical_prices(symbol, days)

        # use cache if fresh enough or has enough data
        if cached_prices:
            latest_ts = max(p.timestamp for p in cached_prices)
            age = datetime.utcnow() - latest_ts
            cache_is_fresh = age < timedelta(hours=4)
            has_enough = len(cached_prices) >= days * 0.5

            if cache_is_fresh or has_enough:
                logger.info(f"using {len(cached_prices)} cached prices for {symbol} (age: {age})")
                return self._format_price_history(cached_prices)

        # fetch from provider
        logger.info(f"fetching historical data for {symbol}")
        outputsize = "compact" if days <= 100 else "full"
        try:
            prices_data = self.provider.get_daily_prices(symbol, outputsize)
        except Exception as e:
            logger.warning(f"provider failed for {symbol}: {e}")
            prices_data = None

        if not prices_data:
            if cached_prices:
                logger.info(f"provider failed, returning {len(cached_prices)} cached prices for {symbol}")
                return self._format_price_history(cached_prices)
            logger.warning(f"no historical data for {symbol}")
            return []

        # save all results to db
        for price_data in prices_data:
            self._save_price(
                symbol=symbol,
                price=Decimal(str(price_data["close"])),
                open_price=Decimal(str(price_data["open"])),
                high=Decimal(str(price_data["high"])),
                low=Decimal(str(price_data["low"])),
                volume=int(float(price_data.get("volume", 0))),
                date=price_data["date"]
            )

        updated_prices = self.asset_repo.get_historical_prices(symbol, days)
        logger.info(f"historical data updated for {symbol}: {len(updated_prices)} records")
        return self._format_price_history(updated_prices)

    def search_assets(self, keywords: str) -> List[Dict[str, Any]]:
        """searches local db first, then provider fallback."""
        local_results = self.asset_repo.search_assets(keywords)

        if local_results:
            logger.info(f"found {len(local_results)} local assets for '{keywords}'")
            return [
                {
                    "symbol": asset.symbol,
                    "name": asset.name,
                    "type": asset.asset_type,
                    "currency": asset.currency,
                    "source": "local"
                }
                for asset in local_results
            ]

        logger.info(f"searching providers for '{keywords}'")
        results = self.provider.search_symbol(keywords)

        if not results:
            return []

        return [
            {
                "symbol": match["symbol"],
                "name": match["name"],
                "type": ASSET_TYPE_MAPPING.get(match.get("type", ""), DEFAULT_ASSET_TYPE),
                "currency": match.get("currency", "USD"),
                "source": "provider"
            }
            for match in results
        ]

    def register_asset(self, symbol: str, name: str, asset_type: str = "STOCK", currency: str = "USD") -> Asset:
        """explicitly registers a new asset in the db."""
        asset = self.asset_repo.get_or_create(
            symbol=symbol.upper(),
            name=name,
            asset_type=asset_type.upper(),
            currency=currency.upper()
        )
        logger.info(f"asset registered: {asset.symbol} - {asset.name}")
        return asset

    def update_portfolio_prices(self, portfolio_id: int) -> int:
        """updates prices for all assets in a portfolio."""
        from app.repositories.portfolio import PortfolioRepository

        portfolio_repo = PortfolioRepository(self.db)
        portfolio = portfolio_repo.get_with_positions(portfolio_id)

        if not portfolio:
            logger.warning(f"portfolio {portfolio_id} not found")
            return 0

        updated_count = 0
        for position in portfolio.assets:
            if position.quantity <= 0:
                continue
            price = self.get_current_price(position.asset_symbol)
            if price:
                position.current_price = price
                updated_count += 1

        portfolio.calculate_metrics()
        self.db.commit()

        logger.info(f"updated {updated_count} prices for portfolio {portfolio_id}")
        return updated_count

    def _is_price_fresh(self, timestamp: datetime, max_age_minutes: int = 240) -> bool:
        """checks if a cached price is still fresh enough (default 4 hours)."""
        age = datetime.utcnow() - timestamp
        return age < timedelta(minutes=max_age_minutes)

    def _save_price(self, symbol: str, price: Decimal, open_price: Decimal, high: Decimal, low: Decimal, volume: int, date: str) -> None:
        """saves a price to the db."""
        try:
            timestamp = datetime.strptime(date, "%Y-%m-%d")
            self.asset_repo.add_price(
                asset_symbol=symbol,
                timestamp=timestamp,
                open_price=float(open_price),
                high_price=float(high),
                low_price=float(low),
                close_price=float(price),
                volume=float(volume)
            )
        except Exception as e:
            logger.error(f"error saving price for {symbol}: {e}")

    def _format_price_history(self, prices: List[AssetPrice]) -> List[Dict[str, Any]]:
        """formats prices for the api response."""
        return [
            {
                "date": price.timestamp.strftime("%Y-%m-%d"),
                "open": float(price.open_price),
                "high": float(price.high_price),
                "low": float(price.low_price),
                "close": float(price.close_price),
                "volume": float(price.volume)
            }
            for price in prices
        ]

    # we do NOT close the provider here because it is a singleton
    # shared across all service instances. closing it would kill
    # the http clients for every future request.
