import enum
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.agent import utcnow


class ActionStatus(str, enum.Enum):
    started = "started"
    success = "success"
    failed = "failed"


# Allowed transitions: a started action may only be finalised. Terminal
# statuses are immutable (facts recorded in history must not be rewritten).
ALLOWED_STATUS_TRANSITIONS: dict[ActionStatus, set[ActionStatus]] = {
    ActionStatus.started: {ActionStatus.success, ActionStatus.failed},
    ActionStatus.success: set(),
    ActionStatus.failed: set(),
}


class Action(Base):
    __tablename__ = "actions"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(
        ForeignKey("agents.id", ondelete="RESTRICT"), index=True
    )
    experiment_id: Mapped[int | None] = mapped_column(
        ForeignKey("experiments.id", ondelete="SET NULL"), index=True, default=None
    )
    action_type: Mapped[str] = mapped_column(String(100), index=True)
    status: Mapped[ActionStatus] = mapped_column(
        Enum(ActionStatus, native_enum=False, values_callable=lambda e: [m.value for m in e]),
        default=ActionStatus.started,
        index=True,
    )
    input_data: Mapped[dict | None] = mapped_column(JSON, default=None)
    output_data: Mapped[dict | None] = mapped_column(JSON, default=None)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    duration_ms: Mapped[float | None] = mapped_column(Float, default=None)
    # created_at: when Agent Core received/created the record. Never confuse
    # it with started_at (real execution start reported by the agent).
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    correlation_id: Mapped[str | None] = mapped_column(
        String(100), index=True, default=None
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None, onupdate=utcnow
    )

    agent: Mapped["Agent"] = relationship(back_populates="actions")  # noqa: F821
    experiment: Mapped["Experiment"] = relationship()  # noqa: F821
