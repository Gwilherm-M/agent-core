from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    agent_type: Mapped[str | None] = mapped_column(String(50), default=None)
    # Soft deactivation: an agent that recorded actions must never be
    # physically deleted, so its history survives.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    # No cascade: deleting an agent must never delete its actions. The FK is
    # ON DELETE RESTRICT at the database level.
    actions: Mapped[list["Action"]] = relationship(  # noqa: F821
        back_populates="agent", passive_deletes=True
    )
