"""Database engine. Kept minimal for now; models and sessions come in Phase 2."""

from sqlalchemy import Engine, create_engine

from jobmarket.config import get_settings


def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)
