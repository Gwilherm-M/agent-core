from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.action import ActionStatus


class ActionBase(BaseModel):
    action_type: str = Field(
        ..., min_length=1, max_length=100, examples=["web_search"]
    )
    input_data: dict[str, Any] | None = Field(
        None, examples=[{"query": "fastapi tutorial", "max_results": 5}]
    )


class ActionCreate(ActionBase):
    experiment_id: int | None = Field(
        None, description="Optional experiment this action belongs to"
    )
    started_at: datetime | None = Field(
        None,
        description="Real execution start time as reported by the agent; "
        "leave unknown rather than guessing",
    )
    correlation_id: str | None = Field(
        None,
        max_length=100,
        description="Optional id linking actions belonging to the same sequence",
    )


class ActionUpdate(BaseModel):
    status: ActionStatus | None = None
    output_data: dict[str, Any] | None = None
    error: str | None = Field(None, examples=["Timeout while calling external API"])
    duration_ms: float | None = Field(None, ge=0, examples=[352.4])
    started_at: datetime | None = Field(
        None, description="Real execution start time as reported by the agent"
    )
    finished_at: datetime | None = Field(
        None, description="Real execution end time as reported by the agent"
    )
    correlation_id: str | None = Field(None, max_length=100)
    experiment_id: int | None = Field(
        None, description="Attach this action to an experiment"
    )


class ActionResponse(ActionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    agent_id: int
    experiment_id: int | None = None
    status: ActionStatus
    output_data: dict[str, Any] | None = None
    error: str | None = None
    duration_ms: float | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    correlation_id: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class ActionListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[ActionResponse]
