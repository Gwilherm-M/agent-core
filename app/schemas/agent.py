from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AgentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["research-agent"])
    description: str | None = Field(
        None, examples=["Agent that performs web research tasks"]
    )
    agent_type: str | None = Field(None, max_length=50, examples=["research"])


class AgentCreate(AgentBase):
    pass


class AgentUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    agent_type: str | None = Field(None, max_length=50)
    is_active: bool | None = Field(
        None,
        description="Deactivate instead of deleting an agent that has history",
    )


class AgentResponse(AgentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AgentListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[AgentResponse]
