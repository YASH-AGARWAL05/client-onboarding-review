import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


def database_url() -> str:
    return os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://intake:local_demo_only@localhost:5432/intake",
    )


def get_engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True)


def database_is_ready() -> bool:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))
    return True
