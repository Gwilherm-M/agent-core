from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_engine_cache: dict[str, object] = {}


def _is_sqlite(url: str) -> bool:
    return url.startswith("sqlite")


def get_engine(url: str | None = None):
    database_url = url or get_settings().database_url
    if database_url not in _engine_cache:
        engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False} if _is_sqlite(database_url) else {},
        )
        if _is_sqlite(database_url):
            @event.listens_for(engine, "connect")
            def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
                # SQLite ignores FK constraints unless this pragma is set on
                # each connection (RESTRICT / SET NULL / CASCADE enforcement).
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        _engine_cache[database_url] = engine
    return _engine_cache[database_url]


def get_session_factory(url: str | None = None) -> sessionmaker:
    return sessionmaker(bind=get_engine(url), autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
