from sqlalchemy import create_engine

from app.core.config import database_url


def make_engine():
    return create_engine(database_url(), pool_pre_ping=True, hide_parameters=True)
