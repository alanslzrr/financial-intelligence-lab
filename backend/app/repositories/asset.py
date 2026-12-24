"""
asset repository

this handles assets and their historical prices
"""
from typing import List, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.repositories.base import BaseRepository
from app.models.asset import Asset, AssetPrice, AssetType


class AssetRepository(BaseRepository[Asset]):
    """repository for financial assets"""

    def __init__(self, db: Session):
        super().__init__(Asset, db)

    def get_by_symbol(self, symbol: str) -> Optional[Asset]:
        """get an asset by its symbol"""
        return self.db.query(Asset).filter(
            Asset.symbol == symbol.upper()
        ).first()

    def search_assets(self, query: str, limit: int = 20) -> List[Asset]:
        """
        search assets by symbol or name

        args:
            query: search term
            limit: max results

        returns:
            list of matching assets
        """
        search = f"%{query}%"
        return self.db.query(Asset).filter(
            or_(
                Asset.symbol.ilike(search),
                Asset.name.ilike(search)
            ),
            Asset.is_active.is_(True)
        ).limit(limit).all()

    def get_or_create(self, symbol: str, name: str, asset_type: AssetType,
                     currency: str = "USD") -> Asset:
        """
        get an asset or create it if it doesnt exist

        args:
            symbol: asset symbol
            name: asset name
            asset_type: type of asset
            currency: currency code

        returns:
            existing or newly created asset
        """
        asset = self.get_by_symbol(symbol)
        if asset:
            return asset

        asset = Asset(
            symbol=symbol.upper(),
            name=name,
            asset_type=asset_type,
            currency=currency
        )
        self.db.add(asset)
        self.db.commit()
        self.db.refresh(asset)
        return asset

    def add_price(self, asset_symbol: str, timestamp: datetime,
                  open_price: float, high_price: float, low_price: float,
                  close_price: float, volume: float) -> AssetPrice:
        """
        add a historical price for an asset with upsert to handle duplicates

        we normalize the timestamp to midnight and update if a record already exists
        this fixes an issue where alpha vantage could return duplicate data causing integrity errors
        """
        # normalize timestamp to midnight for consistency
        timestamp_normalized = timestamp.replace(hour=0, minute=0, second=0, microsecond=0)

        # check if it already exists
        existing = self.db.query(AssetPrice).filter(
            AssetPrice.asset_symbol == asset_symbol.upper(),
            AssetPrice.timestamp == timestamp_normalized
        ).first()

        if existing:
            # update existing values
            existing.open_price = open_price
            existing.high_price = high_price
            existing.low_price = low_price
            existing.close_price = close_price
            existing.volume = volume
            self.db.commit()
            self.db.refresh(existing)
            return existing

        # create new record
        price = AssetPrice(
            asset_symbol=asset_symbol.upper(),
            timestamp=timestamp_normalized,
            open_price=open_price,
            high_price=high_price,
            low_price=low_price,
            close_price=close_price,
            volume=volume
        )
        self.db.add(price)
        self.db.commit()
        self.db.refresh(price)
        return price

    def get_historical_prices(self, symbol: str, days: int = 30) -> List[AssetPrice]:
        """
        get historical prices for an asset

        args:
            symbol: asset symbol
            days: number of days to look back

        returns:
            list of prices ordered by date
        """
        date_from = datetime.utcnow() - timedelta(days=days)
        return self.db.query(AssetPrice).filter(
            AssetPrice.asset_symbol == symbol.upper(),
            AssetPrice.timestamp >= date_from
        ).order_by(AssetPrice.timestamp.asc()).all()
