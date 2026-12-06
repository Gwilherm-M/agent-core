from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends, HTTPException, status

from app.db.session import get_db
from app.models.action import Action
from app.models.agent import Agent
from app.schemas.agent import AgentCreate, AgentListResponse, AgentResponse, AgentUpdate

router = APIRouter(prefix="/agents", tags=["agents"])


def _get_agent_or_404(agent_id: int, db: Session) -> Agent:
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent {agent_id} not found",
        )
    return agent


@router.post(
    "",
    response_model=AgentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an agent",
)
def create_agent(payload: AgentCreate, db: Session = Depends(get_db)) -> Agent:
    agent = Agent(**payload.model_dump())
    db.add(agent)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent name '{payload.name}' already exists",
        )
    db.refresh(agent)
    return agent


@router.get(
    "",
    response_model=AgentListResponse,
    summary="List agents",
)
def list_agents(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> AgentListResponse:
    limit = min(limit, 100)
    total = db.scalar(select(func.count(Agent.id))) or 0
    agents = db.scalars(select(Agent).order_by(Agent.id).offset(skip).limit(limit)).all()
    return AgentListResponse(
        total=total, skip=skip, limit=limit, items=list(agents)
    )


@router.get(
    "/{agent_id}",
    response_model=AgentResponse,
    summary="Get an agent by id",
    responses={404: {"description": "Agent not found"}},
)
def get_agent(agent_id: int, db: Session = Depends(get_db)) -> Agent:
    return _get_agent_or_404(agent_id, db)


@router.patch(
    "/{agent_id}",
    response_model=AgentResponse,
    summary="Partially update an agent",
    responses={404: {"description": "Agent not found"}},
)
def update_agent(
    agent_id: int, payload: AgentUpdate, db: Session = Depends(get_db)
) -> Agent:
    agent = _get_agent_or_404(agent_id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(agent, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent name '{payload.name}' already exists",
        )
    db.refresh(agent)
    return agent


@router.delete(
    "/{agent_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an agent (only possible if it has no recorded actions)",
    responses={
        404: {"description": "Agent not found"},
        409: {"description": "Agent has recorded actions (history preservation)"},
    },
)
def delete_agent(agent_id: int, db: Session = Depends(get_db)) -> None:
    agent = _get_agent_or_404(agent_id, db)
    action_count = (
        db.scalar(select(func.count(Action.id)).where(Action.agent_id == agent_id))
        or 0
    )
    if action_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Agent {agent_id} has {action_count} recorded action(s); "
                "its history cannot be deleted. Deactivate it instead with "
                "PATCH {\"is_active\": false}."
            ),
        )
    db.delete(agent)
    db.commit()

