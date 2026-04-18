"""
portfolio repository

this handles operations related to investment portfolios and their asset positions
"""
from typing import List, Optional
from uuid import UUID
from decimal import Decimal
from sqlalchemy.orm import Session, joinedload

from app.repositories.base import BaseRepository
from app.models.portfolio import Portfolio, PortfolioAsset


class PortfolioRepository(BaseRepository[Portfolio]):
    """repository for portfolio operations"""

    def __init__(self, db: Session):
        super().__init__(Portfolio, db)

    def get_by_user_id(self, user_id: UUID, skip: int = 0, limit: int = 100) -> List[Portfolio]:
        """
        get all portfolios for a user

        args:
            user_id: user id
            skip: offset for pagination
            limit: max results

        returns:
            list of user portfolios
        """
        return self.db.query(Portfolio).filter(
            Portfolio.user_id == user_id
        ).offset(skip).limit(limit).all()

    def get_with_positions(self, portfolio_id: UUID) -> Optional[Portfolio]:
        """
        get a portfolio with all its positions loaded via eager loading

        args:
            portfolio_id: portfolio id

        returns:
            portfolio with positions loaded
        """
        return self.db.query(Portfolio).options(
            joinedload(Portfolio.assets)
        ).filter(Portfolio.id == portfolio_id).first()

    def get_by_user_and_name(self, user_id: UUID, name: str) -> Optional[Portfolio]:
        """
        find a portfolio by user and name

        we use this to validate unique names per user

        args:
            user_id: user id
            name: portfolio name

        returns:
            portfolio if found
        """
        return self.db.query(Portfolio).filter(
            Portfolio.user_id == user_id,
            Portfolio.name == name
        ).first()

    def create_or_update_position(self, portfolio_id: UUID, asset_symbol: str,
                                   quantity: Decimal, average_price: Decimal,
                                   current_price: Decimal,
                                   commit: bool = True) -> PortfolioAsset: #here we create or update the position
        """
        create or update an asset position in the portfolio (upsert)

        args:
            portfolio_id: portfolio id
            asset_symbol: asset symbol
            quantity: amount
            average_price: average purchase price
            current_price: current market price

        returns:
            created or updated portfolio asset
        """
        position = self.db.query(PortfolioAsset).filter(
            PortfolioAsset.portfolio_id == portfolio_id,
            PortfolioAsset.asset_symbol == asset_symbol
        ).first()

        if position:
            # update existing position
            position.quantity = quantity
            position.average_price = average_price
            position.current_price = current_price
        else:
            # create new position
            position = PortfolioAsset(
                portfolio_id=portfolio_id,
                asset_symbol=asset_symbol,
                quantity=quantity,
                average_price=average_price,
                current_price=current_price
            )
            self.db.add(position)

        if commit:
            self.db.commit()
            self.db.refresh(position)
        else:
            self.db.flush()
        return position

    def get_position(self, portfolio_id: UUID, asset_symbol: str) -> Optional[PortfolioAsset]:
        """
        get a specific position from the portfolio

        args:
            portfolio_id: portfolio id
            asset_symbol: asset symbol

        returns:
            position if found
        """
        return self.db.query(PortfolioAsset).filter(
            PortfolioAsset.portfolio_id == portfolio_id,
            PortfolioAsset.asset_symbol == asset_symbol
        ).first()

    def delete_position(self, portfolio_id: UUID, asset_symbol: str,
                        commit: bool = True) -> bool:
        """
        delete a position from the portfolio

        args:
            portfolio_id: portfolio id
            asset_symbol: asset symbol

        returns:
            true if deleted
        """
        position = self.get_position(portfolio_id, asset_symbol)
        if position:
            self.db.delete(position)
            if commit:
                self.db.commit()
            else:
                self.db.flush()
            return True
        return False

    def calculate_portfolio_metrics(self, portfolio_id: UUID,
                                    commit: bool = True) -> None:
        """
        calculate and update portfolio metrics

        this calls the calculate_metrics method on the portfolio model

        args:
            portfolio_id: portfolio id
        """
        portfolio = self.get_with_positions(portfolio_id)
        if portfolio:
            portfolio.calculate_metrics()
            if commit:
                self.db.commit()
            else:
                self.db.flush()
