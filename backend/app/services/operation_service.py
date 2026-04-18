"""
operation service - business logic for financial operations

we provide extra functionality for managing operations:
- advanced queries and filtering
- updating and deleting operations
- operation statistics

note: creating operations and updating positions is handled
in portfolioservice to keep transactional consistency
"""
from typing import Optional, List
from uuid import UUID
from decimal import Decimal
from datetime import datetime, date
from sqlalchemy.orm import Session

from app.models.operation import Operation, OperationType
from app.repositories.operation import OperationRepository
from app.repositories.portfolio import PortfolioRepository


class OperationService:
    """
    service for operation queries and management

    we complement portfolioservice with extra functionality
    focused on individual operation management
    """

    def __init__(self, db: Session):
        """initializes the service with a database session"""
        self.db = db
        self.operation_repo = OperationRepository(db)
        self.portfolio_repo = PortfolioRepository(db)

    def get_operation(self, operation_id: UUID) -> Optional[Operation]:
        """
        gets an operation by its id

        returns the operation or none if not found
        """
        return self.operation_repo.get_by_id(operation_id)

    def get_operations_by_portfolio(self, portfolio_id: UUID,
                                     skip: int = 0,
                                     limit: int = 100) -> List[Operation]:
        """
        gets operations for a portfolio with pagination

        returns a list of operations
        """
        return self.operation_repo.get_by_portfolio(portfolio_id, skip, limit)

    def get_operations_by_asset(self, portfolio_id: UUID,
                                 asset_symbol: str) -> List[Operation]:
        """
        gets all operations for an asset in a portfolio

        returns a list of operations
        """
        return self.operation_repo.get_by_asset(portfolio_id, asset_symbol.upper())

    def get_operations_by_type(self, portfolio_id: UUID,
                                operation_type: OperationType) -> List[Operation]:
        """
        filters operations by type (BUY or SELL)

        returns a list of operations
        """
        return self.operation_repo.get_by_type(portfolio_id, operation_type)

    def get_operations_by_date_range(self, portfolio_id: UUID,
                                      date_from: Optional[date] = None,
                                      date_to: Optional[date] = None) -> List[Operation]:
        """
        filters operations by date range

        both date_from and date_to are inclusive

        returns a list of operations in the range
        """
        return self.operation_repo.get_by_date_range(portfolio_id, date_from, date_to)

    def filter_operations(self, portfolio_id: UUID,
                          asset_symbol: Optional[str] = None,
                          operation_type: Optional[OperationType] = None,
                          date_from: Optional[date] = None,
                          date_to: Optional[date] = None,
                          skip: int = 0,
                          limit: int = 100) -> List[Operation]:
        """
        filters operations with multiple criteria

        all filters are optional and we combine them with AND

        returns a list of operations that match the criteria
        """
        return self.operation_repo.filter_operations(
            portfolio_id=portfolio_id,
            asset_symbol=asset_symbol.upper() if asset_symbol else None,
            operation_type=operation_type,
            date_from=date_from,
            date_to=date_to,
            skip=skip,
            limit=limit
        )

    def update_operation_notes(self, operation_id: UUID,
                                notes: Optional[str]) -> Optional[Operation]:
        """
        updates the notes on an operation

        only notes can be updated, financial values are immutable

        returns the updated operation or none if not found
        """
        operation = self.operation_repo.get_by_id(operation_id)
        if not operation:
            return None

        operation.notes = notes
        return self.operation_repo.update(operation)

    def update_operation(self, operation_id: UUID,
                         operation_date: Optional[datetime] = None,
                         notes: Optional[str] = None) -> Optional[Operation]:
        """
        updates mutable operation metadata.

        quantities, prices, fees and type stay immutable because changing those
        would require replaying the whole position history.
        """
        operation = self.operation_repo.get_by_id(operation_id)
        if not operation:
            return None

        if operation_date is not None:
            operation.operation_date = operation_date
        if notes is not None:
            operation.notes = notes

        return self.operation_repo.update(operation)

    def count_operations(self, portfolio_id: UUID) -> int:
        """
        counts the total number of operations in a portfolio

        returns the operation count
        """
        return self.operation_repo.count_by_portfolio(portfolio_id)

    def get_portfolio_statistics(self, portfolio_id: UUID) -> dict:
        """
        gets operation statistics for a portfolio

        returns a dict with:
        - total_operations: total count
        - total_buys: number of buys
        - total_sells: number of sells
        - total_invested: sum of buys
        - total_withdrawn: sum of sells
        - total_fees: sum of fees
        - unique_assets: number of distinct assets
        """
        operations = self.operation_repo.get_by_portfolio(portfolio_id, skip=0, limit=10000)

        stats = {
            "total_operations": 0,
            "total_buys": 0,
            "total_sells": 0,
            "total_invested": Decimal("0"),
            "total_withdrawn": Decimal("0"),
            "total_fees": Decimal("0"),
            "unique_assets": set()
        }

        for op in operations:
            stats["total_operations"] += 1
            stats["total_fees"] += op.fees
            stats["unique_assets"].add(op.asset_symbol)

            if op.operation_type == OperationType.BUY:
                stats["total_buys"] += 1
                stats["total_invested"] += op.total_amount
            else:
                stats["total_sells"] += 1
                stats["total_withdrawn"] += op.total_amount

        # convert set to count
        stats["unique_assets"] = len(stats["unique_assets"])

        return stats

    def get_asset_statistics(self, portfolio_id: UUID, asset_symbol: str) -> dict:
        """
        gets operation statistics for a specific asset

        returns a dict with stats for the asset
        """
        operations = self.operation_repo.get_by_asset(portfolio_id, asset_symbol.upper())

        stats = {
            "asset_symbol": asset_symbol.upper(),
            "total_operations": 0,
            "total_buys": 0,
            "total_sells": 0,
            "total_quantity_bought": Decimal("0"),
            "total_quantity_sold": Decimal("0"),
            "average_buy_price": Decimal("0"),
            "average_sell_price": Decimal("0"),
            "first_operation_date": None,
            "last_operation_date": None
        }

        buy_total = Decimal("0")
        sell_total = Decimal("0")

        for op in operations:
            stats["total_operations"] += 1

            if op.operation_type == OperationType.BUY:
                stats["total_buys"] += 1
                stats["total_quantity_bought"] += op.quantity
                buy_total += op.quantity * op.price
            else:
                stats["total_sells"] += 1
                stats["total_quantity_sold"] += op.quantity
                sell_total += op.quantity * op.price

            # update dates
            if stats["first_operation_date"] is None or op.operation_date < stats["first_operation_date"]:
                stats["first_operation_date"] = op.operation_date
            if stats["last_operation_date"] is None or op.operation_date > stats["last_operation_date"]:
                stats["last_operation_date"] = op.operation_date

        # calculate averages
        if stats["total_quantity_bought"] > 0:
            stats["average_buy_price"] = buy_total / stats["total_quantity_bought"]
        if stats["total_quantity_sold"] > 0:
            stats["average_sell_price"] = sell_total / stats["total_quantity_sold"]

        return stats
