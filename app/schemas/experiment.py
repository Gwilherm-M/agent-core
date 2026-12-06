from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.experiment import ExperimentStatus


class ExperimentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["minecraft-survival-1"])
    description: str | None = Field(
        None, examples=["Survival run comparing two exploration strategies"]
    )
    config: dict[str, Any] | None = Field(
        None,
        examples=[{"environment": "minecraft", "seed": 42, "max_steps": 10000}],
    )


class ExperimentCreate(ExperimentBase):
    status: ExperimentStatus | None = Field(
        ExperimentStatus.draft,
        description="Initial status: 'draft' or 'running' (running sets started_at)",
    )
    started_at: datetime | None = Field(
        None,
        description="Real experiment start time; defaults to now when starting",
    )


class ExperimentUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    config: dict[str, Any] | None = None
    status: ExperimentStatus | None = Field(
        None,
        description="Target status: draft->running->completed->archived",
    )
    started_at: datetime | None = Field(
        None, description="Real experiment start time"
    )
    ended_at: datetime | None = Field(
        None, description="Real experiment end time"
    )


class ExperimentResponse(ExperimentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: ExperimentStatus
    started_at: datetime | None = None
    ended_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ExperimentListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[ExperimentResponse]
