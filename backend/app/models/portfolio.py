"""
orm models for investment portfolios

we define the sqlalchemy models for:
- Portfolio: user investment portfolio
- PortfolioAsset: individual asset position within a portfolio

we use Decimal for financial calculations to avoid the rounding errors
that come with float (this is critical in financial apps)
"""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Column, String, DateTime, ForeignKey, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class Portfolio(Base):
    """
    user investment portfolio

    this represents a portfolio holding multiple financial assets.
    a user can have several portfolios (eg "long term", "trading", etc)

    we store calculated metrics that get updated when positions change.
    we use Decimal(15, 2) which supports values up to 9,999,999,999,999.99

    fields:
        id: portfolio uuid
        user_id: portfolio owner
        name: descriptive name (eg "conservative portfolio")
        description: optional description
        base_currency: base currency for calculations (USD, EUR, etc)
        total_value: current total value of all assets
        total_cost: total acquisition cost (sum of purchases)
        total_gain_loss: total gain/loss (total_value - total_cost)
        total_gain_loss_percent: gain/loss percentage
    """
    __tablename__ = "portfolios"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # foreign key to the owner user
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # portfolio info
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    base_currency = Column(String(3), default="USD", nullable=False)
    
    # calculated financial metrics
    # Decimal(15, 2): 15 total digits, 2 decimals (enough for millions with cents)
    total_value = Column(Numeric(15, 2), default=0, nullable=False)  # current value
    total_cost = Column(Numeric(15, 2), default=0, nullable=False)  # acquisition cost
    total_gain_loss = Column(Numeric(15, 2), default=0, nullable=False)  # absolute gain/loss
    total_gain_loss_percent = Column(Numeric(8, 4), default=0, nullable=False)  # gain/loss %
    
    # timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # relationships
    user = relationship("User", back_populates="portfolios")
    assets = relationship("PortfolioAsset", back_populates="portfolio", cascade="all, delete-orphan")
    operations = relationship("Operation", back_populates="portfolio", cascade="all, delete-orphan")
    
    # constraint: a user cannot have two portfolios with the same name
    __table_args__ = (
        UniqueConstraint('user_id', 'name', name='uq_user_portfolio_name'),
    )
    
    def calculate_metrics(self) -> None:
        """
        we calculate and update the financial metrics of the portfolio

        this goes through all positions (assets) and sums their values and costs.
        we call this method after creating/updating/deleting operations

        we keep this logic in the model because it is intrinsic to what a portfolio is
        """
        total_value = Decimal('0.00')
        total_cost = Decimal('0.00')
        
        # sum values and costs from all positions
        for asset in self.assets:
            if asset.quantity > 0:  # only consider open positions
                total_value += asset.calculate_position_value()
                total_cost += asset.quantity * asset.average_price
        
        self.total_value = total_value
        self.total_cost = total_cost
        self.total_gain_loss = total_value - total_cost
        
        # calculate gain/loss percentage (avoid division by zero)
        if total_cost > 0:
            self.total_gain_loss_percent = (self.total_gain_loss / total_cost) * Decimal('100')
        else:
            self.total_gain_loss_percent = Decimal('0.00')
    
    def __repr__(self) -> str:
        return f"<Portfolio(name='{self.name}', value={self.total_value})>"


class PortfolioAsset(Base):
    """
    position of a specific asset within a portfolio

    this represents how much of an asset the user holds in this portfolio
    for example: "10 shares of AAPL at an average price of $150.50"

    the average price gets updated with each purchase using FIFO or
    weighted average (implemented in the operations service)

    fields:
        id: position uuid
        portfolio_id: portfolio it belongs to
        asset_symbol: asset symbol (AAPL, BTC, etc)
        quantity: number of units of the asset
        average_price: average acquisition price
        current_price: latest stored reference price for the position
    """
    __tablename__ = "portfolio_assets"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # foreign key
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # asset info
    # we use the symbol directly instead of a FK to Asset for academic simplicity
    # in production we would use a FK for referential integrity
    asset_symbol = Column(String(20), nullable=False)
    
    # position data
    quantity = Column(Numeric(20, 8), nullable=False)  # 8 decimals for crypto (BTC has 8 decimals)
    average_price = Column(Numeric(15, 2), nullable=False)  # average purchase price
    current_price = Column(Numeric(15, 2), default=0, nullable=False)  # last stored reference price (operation seed or later market refresh)
    
    # timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # relationships
    portfolio = relationship("Portfolio", back_populates="assets")

    # constraint: a portfolio cannot have two entries for the same asset
    __table_args__ = (
        UniqueConstraint('portfolio_id', 'asset_symbol', name='uq_portfolio_asset'),
    )
    
    def calculate_position_value(self) -> Decimal:
        """
        we calculate the current value of the position

        value = quantity x current_price

        returns:
            Decimal: total position value in the portfolio currency
        """
        return self.quantity * self.current_price
    
    def calculate_position_gain_loss(self) -> Decimal:
        """
        we calculate the gain/loss of the position

        gain = (current_price - average_price) x quantity

        returns:
            Decimal: gain or loss for this position
        """
        return (self.current_price - self.average_price) * self.quantity
    
    def calculate_position_gain_loss_percent(self) -> Decimal:
        """
        we calculate the gain/loss percentage

        returns:
            Decimal: gain/loss percentage
        """
        if self.average_price > 0:
            return ((self.current_price - self.average_price) / self.average_price) * Decimal('100')
        return Decimal('0.00')
    
    def __repr__(self) -> str:
        return f"<PortfolioAsset(symbol='{self.asset_symbol}', qty={self.quantity}, price={self.current_price})>"
