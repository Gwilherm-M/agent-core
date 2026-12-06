import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import Base

_LABEL_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def validate_label(label: str | None) -> str | None:
    """Reject labels that could influence the archive file path."""
    if label is None:
        return None
    if not _LABEL_PATTERN.fullmatch(label):
        raise ValueError(
            "Invalid label: only letters, digits, '_' and '-' are allowed"
        )
    return label


def get_database_path(db: Session) -> Path:
    """Return the file path of the SQLite database bound to this session."""
    url = db.get_bind().url
    if not url.drivername.startswith("sqlite"):
        raise ValueError(
            "Database administration is only supported for SQLite databases"
        )
    database = url.database
    if not database or database == ":memory:":
        raise ValueError(
            "Database administration requires a file-backed SQLite database"
        )
    return Path(database)


def get_archives_dir() -> Path:
    return Path(get_settings().archives_dir)


def archive_database(db: Session, label: str | None = None) -> Path:
    """Create a consistent copy of the database in the archives directory."""
    validate_label(label)
    source_path = get_database_path(db)
    archives_dir = get_archives_dir()
    archives_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    base_name = f"{label}_{source_path.stem}" if label else source_path.stem
    suffix = source_path.suffix or ".db"
    destination = archives_dir / f"{base_name}_{stamp}{suffix}"
    counter = 1
    while destination.exists():
        destination = archives_dir / f"{base_name}_{stamp}_{counter}{suffix}"
        counter += 1

    # Guarantee the archive never escapes the configured directory.
    if destination.resolve().parent != archives_dir.resolve():
        raise ValueError("Archive destination escapes the archives directory")

    # Use the SQLite backup API: consistent snapshot even while connections are open.
    source = sqlite3.connect(str(source_path))
    target = sqlite3.connect(str(destination))
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    return destination


def reset_database(db: Session) -> None:
    """Drop all tables and recreate them empty, on the same database file."""
    engine = db.get_bind()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
