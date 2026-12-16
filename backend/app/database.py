"""SQLite engine creation, schema initialization, and FastAPI session dependency."""

from collections.abc import Generator

from fastapi import Request
from sqlalchemy import Engine, event
from sqlmodel import Session, SQLModel, create_engine

from app.models import PriorityConfig


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLite engine with foreign key enforcement enabled."""
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args)

    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def init_db(engine: Engine) -> None:
    """Create database tables and ensure the singleton PriorityConfig row exists."""
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        config = session.get(PriorityConfig, 1)
        if config is None:
            session.add(PriorityConfig(id=1))
            session.commit()


def get_session(request: Request) -> Generator[Session, None, None]:
    """Yield a SQLModel session bound to the app state engine."""
    with Session(request.app.state.engine) as session:
        yield session
