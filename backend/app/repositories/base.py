"""
generic base repository with common crud operations

we use this base class so every repository gets the same crud methods for free
it uses a typevar so it works with any orm model
"""
from typing import Generic, TypeVar, Type, List, Optional
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import Base


# t can be any model that inherits from base
ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """
    generic base repository with standard crud operations

    we provide common methods like create, get, update, delete and count
    specific repositories inherit from this and add their own domain methods
    """

    def __init__(self, model: Type[ModelType], db: Session):
        """
        initialize the repository

        args:
            model: the orm model class (eg user, portfolio)
            db: sqlalchemy session
        """
        self.model = model
        self.db = db

    def create(self, obj: ModelType) -> ModelType:
        """
        create a new entity in the database

        args:
            obj: model instance to create

        returns:
            the created entity with its assigned id

        raises:
            sqlalchemyerror: if the insert fails
        """
        try:
            self.db.add(obj)
            self.db.commit()
            self.db.refresh(obj)  # reload to get generated values like id and timestamps
            return obj
        except SQLAlchemyError as e:
            self.db.rollback()
            raise e

    def get_by_id(self, id: UUID) -> Optional[ModelType]:
        """
        get an entity by its id

        args:
            id: uuid of the entity

        returns:
            the entity if it exists, none otherwise
        """
        return self.db.query(self.model).filter(self.model.id == id).first()

    def get_all(self, skip: int = 0, limit: int = 100) -> List[ModelType]:
        """
        get all entities with pagination

        args:
            skip: number of records to skip
            limit: max number of records to return

        returns:
            list of entities
        """
        return self.db.query(self.model).offset(skip).limit(limit).all()

    def update(self, obj: ModelType) -> ModelType:
        """
        update an existing entity

        args:
            obj: model instance with changes

        returns:
            the updated entity

        raises:
            sqlalchemyerror: if the update fails
        """
        try:
            self.db.commit()
            self.db.refresh(obj)
            return obj
        except SQLAlchemyError as e:
            self.db.rollback()
            raise e

    def delete(self, id: UUID) -> bool:
        """
        delete an entity by its id

        args:
            id: uuid of the entity to delete

        returns:
            true if deleted, false if it didnt exist

        raises:
            sqlalchemyerror: if the delete fails
        """
        try:
            obj = self.get_by_id(id)
            if obj:
                self.db.delete(obj)
                self.db.commit()
                return True
            return False
        except SQLAlchemyError as e:
            self.db.rollback()
            raise e

    def count(self) -> int:
        """
        count total entities

        returns:
            total number of records
        """
        return self.db.query(self.model).count()

    def exists(self, id: UUID) -> bool:
        """
        check if an entity with the given id exists

        args:
            id: uuid to check

        returns:
            true if it exists, false otherwise
        """
        return self.db.query(self.model).filter(self.model.id == id).count() > 0
