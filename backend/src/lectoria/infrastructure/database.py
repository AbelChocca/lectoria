from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str) -> Engine:
    """Create a lazy engine; opening a connection is a later operation."""
    return create_engine(database_url, pool_pre_ping=True)
