from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.admin import (
    archive_database,
    get_archives_dir,
    get_database_path,
    reset_database,
)
from app.db.session import get_db
from app.models.action import Action
from app.models.agent import Agent

router = APIRouter(prefix="/admin/db", tags=["admin"])


class ArchiveResponse(BaseModel):
    archived_to: str
    size_bytes: int


class ResetResponse(BaseModel):
    archived_to: str
    recreated: bool = True


class ArchiveEntry(BaseModel):
    name: str
    size_bytes: int
    archived_at: datetime


class ArchiveListResponse(BaseModel):
    archives_dir: str
    total: int
    items: list[ArchiveEntry]


class StatsResponse(BaseModel):
    database_path: str
    size_bytes: int
    agents: int
    actions: int


def _file_size(path: Path) -> int:
    return path.stat().st_size if path.exists() else 0


@router.get(
    "/stats",
    response_model=StatsResponse,
    summary="Database statistics (row counts and file size)",
)
def get_stats(db: Session = Depends(get_db)) -> StatsResponse:
    database_path = get_database_path(db)
    return StatsResponse(
        database_path=str(database_path),
        size_bytes=_file_size(database_path),
        agents=db.scalar(select(func.count(Agent.id))) or 0,
        actions=db.scalar(select(func.count(Action.id))) or 0,
    )


@router.post(
    "/archive",
    response_model=ArchiveResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Archive the current database into a timestamped copy",
)
def archive(
    label: str | None = Query(
        None,
        pattern=r"^[A-Za-z0-9_-]+$",
        min_length=1,
        max_length=100,
        description="Optional label: letters, digits, '_' and '-' only",
    ),
    db: Session = Depends(get_db),
) -> ArchiveResponse:
    try:
        destination = archive_database(db, label)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        )
    return ArchiveResponse(
        archived_to=str(destination), size_bytes=_file_size(destination)
    )


@router.post(
    "/reset",
    response_model=ResetResponse,
    summary="Archive the database, then recreate an empty one",
    description=(
        "Destructive: drops all tables and recreates them empty. "
        "A timestamped archive of the current database is always created first."
    ),
)
def reset(
    label: str | None = Query(
        None,
        pattern=r"^[A-Za-z0-9_-]+$",
        min_length=1,
        max_length=100,
        description="Optional archive label",
    ),
    db: Session = Depends(get_db),
) -> ResetResponse:
    try:
        destination = archive_database(db, label)
        reset_database(db)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        )
    return ResetResponse(archived_to=str(destination))


@router.get(
    "/archives",
    response_model=ArchiveListResponse,
    summary="List database archives",
)
def list_archives() -> ArchiveListResponse:
    archives_dir = get_archives_dir()
    entries: list[ArchiveEntry] = []
    if archives_dir.exists():
        for path in sorted(
            archives_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True
        ):
            if path.is_file():
                entries.append(
                    ArchiveEntry(
                        name=path.name,
                        size_bytes=path.stat().st_size,
                        archived_at=datetime.fromtimestamp(
                            path.stat().st_mtime, tz=timezone.utc
                        ),
                    )
                )
    return ArchiveListResponse(
        archives_dir=str(archives_dir), total=len(entries), items=entries
    )
