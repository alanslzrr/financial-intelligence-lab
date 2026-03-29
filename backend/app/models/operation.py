"""
orm models for financial operations (buy/sell)

we define:
- OperationType: enum for operation types (BUY, SELL)
- Operation: model that records each buy or sell transaction

we store every operation for:
1. audit: full transaction history
2. reports: performance and tax analysis
3. calculations: updating average price on positions
"""
import uuid
import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Column, String, DateTime, ForeignKey, Numeric, Enum as SQLEnum, Text, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class OperationType(str, enum.Enum):
    """
    type of financial operation

    BUY: buying assets (increases position)
    SELL: selling assets (decreases position)

    we inherit from str so it is automatically json-serializable (useful for rest apis)
    """
    BUY = "BUY"
    SELL = "SELL"


class Operation(Base):
    """
    record of a buy or sell operation

    each operation affects an asset position in a portfolio:
    - BUY: increases quantity, updates average_price
    - SELL: decreases quantity, realizes gain/loss

    we store fees separately for transparency.
    total_amount includes fees to reflect the real cost/income

    fields:
        id: operation uuid
        portfolio_id: portfolio where it runs
        asset_symbol: asset being traded
        operation_type: BUY or SELL
        quantity: number of assets traded
        price: unit execution price
        fees: operation fees
        total_amount: total amount (quantity x price +/- fees)
        operation_date: date/time of the operation
        notes: optional user notes
    """
    __tablename__ = "operations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # foreign key to portfolio
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # operation info
    asset_symbol = Column(String(20), nullable=False, index=True)
    operation_type = Column(SQLEnum(OperationType), nullable=False)
    
    # financial data
    # quantity: 20 digits with 8 decimals (for crypto)
    quantity = Column(Numeric(20, 8), nullable=False)
    
    # price: unit price at which the operation was executed
    price = Column(Numeric(15, 2), nullable=False)
    
    # fees: broker/exchange commissions
    fees = Column(Numeric(10, 2), default=0, nullable=False)
    
    # total_amount: calculated differently depending on operation type
    # BUY: (quantity x price) + fees (what we pay)
    # SELL: (quantity x price) - fees (what we receive)
    total_amount = Column(Numeric(15, 2), nullable=False)
    
    # operation date (can differ from created_at if registered retroactively)
    operation_date = Column(DateTime, nullable=False, index=True)
    
    # optional user notes
    notes = Column(Text, nullable=True)
    
    # audit timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # relationship with Portfolio
    portfolio = relationship("Portfolio", back_populates="operations")
    
    # constraints: values must be positive (database level validation)
    __table_args__ = (
        CheckConstraint('quantity > 0', name='check_quantity_positive'),
        CheckConstraint('price > 0', name='check_price_positive'),
        CheckConstraint('fees >= 0', name='check_fees_non_negative'),
    )
    
    def calculate_total(self) -> Decimal:
        """
        we calculate the total amount of the operation based on its type

        BUY: total = (quantity x price) + fees
             this represents what we pay to acquire the assets

        SELL: total = (quantity x price) - fees
              this represents what we receive from selling the assets

        we call this before saving the operation to make sure total_amount is always correct

        returns:
            Decimal: total amount of the operation
        """
        base_amount = self.quantity * self.price
        
        if self.operation_type == OperationType.BUY:
            # on buy, fees are added (total cost)
            return base_amount + self.fees
        else:  # SELL
            # on sell, fees are subtracted (net income)
            return base_amount - self.fees
    
    def __repr__(self) -> str:
        return f"<Operation({self.operation_type} {self.quantity} {self.asset_symbol} @ {self.price})>"
