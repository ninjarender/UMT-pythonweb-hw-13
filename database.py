"""Database engine, session factory, and FastAPI dependency."""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency that provides a database session per request.

    Yields:
        A :class:`sqlalchemy.orm.Session` that is automatically closed after
        the request completes (even on error).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
