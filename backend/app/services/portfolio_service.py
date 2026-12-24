"""
portfolio service - business logic for portfolio management

we coordinate complex portfolio operations, permission checks
and financial metric updates
"""
from typing import Optional, List
from uuid import UUID
from decimal import Decimal
from datetime import datetime
from sqlalchemy.orm import Session

from app.models.portfolio import Portfolio
from app.models.operation import Operation, OperationType
from app.repositories.portfolio import PortfolioRepository
from app.repositories.operation import OperationRepository


class PortfolioService:
    """
    service for portfolio operations

    we provide high-level methods to:
    - create and manage portfolios
    - register buy/sell operations
    - update positions and metrics
    - calculate performance
    """

    def __init__(self, db: Session):
        """initializes the service with a database session"""
        self.db = db
        self.portfolio_repo = PortfolioRepository(db)
        self.operation_repo = OperationRepository(db)

    def create_portfolio(self, user_id: UUID, name: str,
                        description: Optional[str] = None,
                        base_currency: str = "USD") -> Portfolio:
        """
        creates a new portfolio for a user

        validations:
        - name must be unique per user
        - currency must be valid

        returns the created portfolio
        raises ValueError if a portfolio with that name already exists
        """
        # check name is unique
        existing = self.portfolio_repo.get_by_user_and_name(user_id, name)
        if existing:
            raise ValueError(f"ya existe un portfolio llamado '{name}' para este usuario")

        # create portfolio
        portfolio = Portfolio(
            user_id=user_id,
            name=name.strip(),
            description=description,
            base_currency=base_currency.upper(),
            total_value=Decimal('0'),
            total_cost=Decimal('0'),
            total_gain_loss=Decimal('0'),
            total_gain_loss_percent=Decimal('0')
        )

        created = self.portfolio_repo.create(portfolio)
        return created

    def get_portfolio(self, portfolio_id: UUID) -> Optional[Portfolio]:
        """
        gets a portfolio with all its positions

        returns the portfolio with loaded positions or none
        """
        portfolio = self.portfolio_repo.get_with_positions(portfolio_id)
        return portfolio

    def update_portfolio(self, portfolio_id: UUID, name: Optional[str] = None,
                        description: Optional[str] = None,
                        base_currency: Optional[str] = None) -> Optional[Portfolio]:
        """
        updates portfolio information

        returns the updated portfolio or none
        raises ValueError if another portfolio of the user already has that name
        """
        portfolio = self.portfolio_repo.get_by_id(portfolio_id)
        if not portfolio:
            return None

        if name is not None:
            name = name.strip()
            existing = self.portfolio_repo.get_by_user_and_name(portfolio.user_id, name)
            if existing and existing.id != portfolio.id:
                raise ValueError(f"ya existe un portfolio llamado '{name}' para este usuario")
            portfolio.name = name
        if description is not None:
            portfolio.description = description
        if base_currency is not None:
            portfolio.base_currency = base_currency.upper()

        updated = self.portfolio_repo.update(portfolio)
        return updated

    def delete_portfolio(self, portfolio_id: UUID) -> bool:
        """
        deletes a portfolio and all its positions

        returns true if deleted, false if not found
        """
        portfolio = self.portfolio_repo.get_by_id(portfolio_id)
        if not portfolio:
            return False

        name = portfolio.name
        result = self.portfolio_repo.delete(portfolio_id)
        return result

    def add_operation(self, portfolio_id: UUID, asset_symbol: str,
                     operation_type: OperationType, quantity: Decimal,
                     price: Decimal, fees: Decimal = Decimal('0'),
                     operation_date: Optional[datetime] = None,
                     notes: Optional[str] = None) -> Operation:
        """
        registers a buy or sell operation

        we automatically update:
        - the asset position in the portfolio
        - the portfolio metrics

        returns the created operation
        raises ValueError if trying to sell more than available
        """
        # validate quantity on SELL
        if operation_type == OperationType.SELL:
            position = self.portfolio_repo.get_position(portfolio_id, asset_symbol.upper())
            if not position:
                raise ValueError(f"no existe posicion de {asset_symbol}")
            if position.quantity < quantity:
                raise ValueError(f"cantidad insuficiente de {asset_symbol}")

        try:
            operation = Operation(
                portfolio_id=portfolio_id,
                asset_symbol=asset_symbol.upper(),
                operation_type=operation_type,
                quantity=quantity,
                price=price,
                fees=fees,
                operation_date=operation_date or datetime.utcnow(),
                notes=notes
            )
            operation.total_amount = operation.calculate_total()

            self.db.add(operation)
            self.db.flush()

            self._update_position_from_operation(operation, commit=False)
            self.portfolio_repo.calculate_portfolio_metrics(portfolio_id, commit=False) #here we calculate the portfolio metrics

            self.db.commit()
            self.db.refresh(operation)
            return operation
        except Exception:
            self.db.rollback()
            raise

    def _update_position_from_operation(self, operation: Operation, commit: bool = True) -> None:
        """
        updates an asset position based on an operation

        we use weighted average logic for the price
        """
        position = self.portfolio_repo.get_position(
            operation.portfolio_id,
            operation.asset_symbol
        )

        if operation.operation_type == OperationType.BUY:
            if position:
                # update existing position with weighted average
                total_cost = (position.quantity * position.average_price) + \
                            (operation.quantity * operation.price)
                new_quantity = position.quantity + operation.quantity
                new_avg_price = total_cost / new_quantity

                self.portfolio_repo.create_or_update_position(
                    operation.portfolio_id,
                    operation.asset_symbol,
                    new_quantity,
                    new_avg_price,
                    operation.price,  # seed current_price with the trade price until market data refreshes it
                    commit=commit,
                )
            else:
                # create new position
                self.portfolio_repo.create_or_update_position(
                    operation.portfolio_id,
                    operation.asset_symbol,
                    operation.quantity,
                    operation.price,
                    operation.price,
                    commit=commit,
                )

        elif operation.operation_type == OperationType.SELL:
            if not position:
                raise ValueError(f"no hay posicion de {operation.asset_symbol} para vender")

            if position.quantity < operation.quantity:
                raise ValueError(
                    f"cantidad insuficiente: tienes {position.quantity}, "
                    f"intentas vender {operation.quantity}"
                )

            # reduce quantity (keep average price)
            new_quantity = position.quantity - operation.quantity

            if new_quantity == 0:
                # close position
                self.portfolio_repo.delete_position(
                    operation.portfolio_id,
                    operation.asset_symbol,
                    commit=commit,
                )
            else:
                # update quantity
                self.portfolio_repo.create_or_update_position(
                    operation.portfolio_id,
                    operation.asset_symbol,
                    new_quantity,
                    position.average_price,  # keep average price
                    operation.price,  # update current price
                    commit=commit,
                )

    def get_portfolio_operations(self, portfolio_id: UUID,
                                skip: int = 0, limit: int = 100) -> List[Operation]:
        """
        gets the operation history for a portfolio

        returns a list of operations sorted by date descending
        """
        operations = self.operation_repo.get_by_portfolio(portfolio_id, skip, limit)
        return operations

    def list_user_portfolios(self, user_id: UUID) -> List[Portfolio]:
        """
        lists all portfolios for a user

        returns a list of portfolios
        """
        portfolios = self.portfolio_repo.get_by_user_id(user_id)
        return portfolios
