"""
orm models for financial assets and their prices

we define:
- AssetType: enum for asset types (STOCK, ETF, CRYPTO)
- Asset: catalog of available assets
- AssetPrice: price history for technical analysis

we can populate the catalog initially with common assets and expand it
when users trade new symbols
"""
import uuid
import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Column, String, DateTime, ForeignKey, Numeric, Enum as SQLEnum, Text, UniqueConstraint, Index, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class AssetType(str, enum.Enum):
    """
    type of financial asset

    STOCK: stocks (eg AAPL, GOOGL)
    ETF: exchange traded funds (eg SPY, QQQ)
    CRYPTO: cryptocurrencies (eg BTC, ETH)

    we use this classification to:
    - apply type-specific validations
    - filter searches
    - show relevant info in the ui
    """
    STOCK = "STOCK"
    ETF = "ETF"
    CRYPTO = "CRYPTO"


class Asset(Base):
    """
    catalog of available financial assets

    we store basic info for each tradable asset.
    assets can be created automatically when a user
    trades a new symbol (get_or_create pattern)

    fields:
        id: asset uuid
        symbol: unique symbol (AAPL, BTC, etc) - main identifier
        name: full name of the asset
        asset_type: type (STOCK, ETF, CRYPTO)
        currency: currency it trades in (USD, EUR, etc)
        exchange: stock exchange or crypto exchange (optional)
        description: asset description
        is_active: flag to deactivate assets without deleting them
    """
    __tablename__ = "assets"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # unique asset symbol (business key)
    # we keep it uppercase for consistency
    symbol = Column(String(20), unique=True, nullable=False, index=True)
    
    # asset info
    name = Column(String(255), nullable=False)
    asset_type = Column(SQLEnum(AssetType), nullable=False, index=True)
    
    # currency it trades in (iso 4217)
    currency = Column(String(3), default="USD", nullable=False)
    
    # exchange (NYSE, NASDAQ, Binance, etc)
    exchange = Column(String(50), nullable=True)
    
    # optional description
    description = Column(Text, nullable=True)
    
    # flag to deactivate assets
    is_active = Column(Boolean, default=True, nullable=False)
    
    # timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # one-to-many relationship with historical prices
    prices = relationship("AssetPrice", back_populates="asset", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Asset(symbol='{self.symbol}', name='{self.name}', type={self.asset_type})>"


class AssetPrice(Base):
    """
    asset price history

    we store ohlcv data (open, high, low, close, volume) for
    technical analysis and historical charts

    we can fetch prices from apis like alpha vantage and store them
    to reduce api calls and allow offline analysis

    fields:
        id: price record uuid
        asset_symbol: asset symbol
        timestamp: time of the price (can be daily, hourly, etc)
        open_price: opening price
        high_price: highest price
        low_price: lowest price
        close_price: closing price
        volume: traded volume
    """
    __tablename__ = "asset_prices"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # foreign key to asset (we use the symbol directly for simplicity)
    asset_symbol = Column(String(20), ForeignKey('assets.symbol', ondelete='CASCADE'), nullable=False, index=True)
    
    # price timestamp (includes date and time)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # ohlcv data (open, high, low, close, volume)
    # Numeric(15, 4): supports up to 99,999,999,999.9999 (4 decimals for precision)
    open_price = Column(Numeric(15, 4), nullable=False)
    high_price = Column(Numeric(15, 4), nullable=False)
    low_price = Column(Numeric(15, 4), nullable=False)
    close_price = Column(Numeric(15, 4), nullable=False)
    
    # volume: number of units traded
    volume = Column(Numeric(20, 2), nullable=False)
    
    # audit timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # many-to-one relationship with Asset
    asset = relationship("Asset", back_populates="prices")
    
    # constraints:
    # 1. an asset cannot have two prices at the same timestamp
    # 2. composite index for fast queries by symbol and date
    __table_args__ = (
        UniqueConstraint('asset_symbol', 'timestamp', name='uq_asset_price_timestamp'),
        Index('idx_asset_symbol_timestamp', 'asset_symbol', 'timestamp'),
    )
    
    def __repr__(self) -> str:
        return f"<AssetPrice(symbol='{self.asset_symbol}', timestamp='{self.timestamp}', close={self.close_price})>"
