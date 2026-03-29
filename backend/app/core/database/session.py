"""
database engine and session setup for sqlalchemy.

this module handles the connection to postgresql and gives us:
- engine: connection engine with a connection pool
- sessionlocal: session factory for transactions
- base: declarative base class for all orm models
- get_db(): fastapi dependency that manages session lifecycle

we use dependency injection with get_db so that:
1. each request gets its own db session
2. sessions close automatically when the request finishes
3. we can easily mock it for testing
"""
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session

from app.core.config import settings

# database engine
engine = create_engine(
    settings.DATABASE_URL,
    echo=False,  # we turn off sql logging to keep the output clean
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW
)

# session factory: calling sessionlocal() gives us a new session each time
# autocommit=false: transactions must be committed explicitly (safer)
# autoflush=false: flushing changes to db is controlled manually
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# declarative base for all orm models
# every model inherits from this to get orm functionality
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    fastapi dependency that gives us a database session.

    we use this in endpoints so each request gets its own session
    that closes automatically when the request is done.

    usage:
        @app.get("/users")
        def get_users(db: session = depends(get_db)):
            return db.query(user).all()

    the try-finally pattern makes sure:
    - the session always closes, even if there are errors
    - we dont leak database connections
    - each request has its own independent session

    yields:
        session: sqlalchemy session ready to use
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
