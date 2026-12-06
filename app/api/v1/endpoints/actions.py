from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.db.session import get_db
from app.models.action import (
    ALLOWED_STATUS_TRANSITIONS,
    Action,
    ActionStatus,
)
from app.models.agent import Agent, utcnow
from app.models.experiment import Experiment
from app.schemas.action import (
    ActionCreate,
    ActionListResponse,
    ActionResponse,
    ActionUpdate,
)

router = APIRouter(tags=["actions"])


def _naive(dt: datetime | None) -> datetime | None:
    # SQLite stores datetimes without timezone info; compare on the naive part.
    return dt.replace(tzinfo=None) if dt is not None else None


def _check_chronology(started_at: datetime | None, finished_at: datetime | None) -> None:
    started = _naive(started_at)
    finished = _naive(finished_at)
    if started is not None and finished is not None and finished < started:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="finished_at must be later than or equal to started_at",
        )


def _get_experiment_or_404(experiment_id: int, db: Session) -> Experiment:
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} not found",
        )
    return experiment


def list_actions_response(
    db: Session,
    skip: int,
    limit: int,
    agent_id: int | None = None,
    action_type: str | None = None,
    action_status: ActionStatus | None = None,
    experiment_id: int | None = None,
) -> ActionListResponse:
    """Shared query logic for /actions and /experiments/{id}/actions."""
    limit = min(limit, 100)
    query = select(Action)
    count_query = select(func.count(Action.id))
    filters = {
        Action.agent_id: agent_id,
        Action.action_type: action_type,
        Action.status: action_status,
        Action.experiment_id: experiment_id,
    }
    for column, value in filters.items():
        if value is not None:
            query = query.where(column == value)
            count_query = count_query.where(column == value)

    total = db.scalar(count_query) or 0
    actions = db.scalars(
        query.order_by(Action.created_at.desc(), Action.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    return ActionListResponse(
        total=total, skip=skip, limit=limit, items=list(actions)
    )


@router.post(
    "/agents/{agent_id}/actions",
    response_model=ActionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a new action for an agent",
    responses={
        404: {"description": "Agent or experiment not found"},
        409: {"description": "Agent is deactivated"},
    },
)
def create_action(
    agent_id: int, payload: ActionCreate, db: Session = Depends(get_db)
) -> Action:
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent {agent_id} not found",
        )
    if not agent.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent {agent_id} is deactivated and cannot record new actions",
        )
    if payload.experiment_id is not None:
        _get_experiment_or_404(payload.experiment_id, db)
    # finished_at cannot be provided at creation time (actions always start
    # as 'started'), so the chronology rule cannot be violated here; the
    # check is kept so the invariant holds on every write path.
    _check_chronology(payload.started_at, None)
    action = Action(
        agent_id=agent_id,
        **payload.model_dump(),
    )
    db.add(action)
    db.commit()
    db.refresh(action)
    return action


@router.get(
    "/actions",
    response_model=ActionListResponse,
    summary="List actions with optional filters",
)
def list_actions(
    agent_id: int | None = Query(None, description="Filter by agent id"),
    action_type: str | None = Query(None, description="Filter by action type"),
    status_filter: ActionStatus | None = Query(
        None, alias="status", description="Filter by action status"
    ),
    experiment_id: int | None = Query(
        None, description="Filter by experiment id"
    ),
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> ActionListResponse:
    return list_actions_response(
        db,
        skip=skip,
        limit=limit,
        agent_id=agent_id,
        action_type=action_type,
        action_status=status_filter,
        experiment_id=experiment_id,
    )


@router.get(
    "/actions/{action_id}",
    response_model=ActionResponse,
    summary="Get an action by id",
    responses={404: {"description": "Action not found"}},
)
def get_action(action_id: int, db: Session = Depends(get_db)) -> Action:
    action = db.get(Action, action_id)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Action {action_id} not found",
        )
    return action


@router.patch(
    "/actions/{action_id}",
    response_model=ActionResponse,
    summary="Update an action outcome (status, output, error, duration)",
    responses={
        404: {"description": "Action or experiment not found"},
        409: {"description": "Action is finalised or transition is invalid"},
        422: {"description": "Chronology is invalid (finished_at < started_at)"},
    },
)
def update_action(
    action_id: int, payload: ActionUpdate, db: Session = Depends(get_db)
) -> Action:
    action = db.get(Action, action_id)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Action {action_id} not found",
        )

    updates = payload.model_dump(exclude_unset=True)

    if payload.experiment_id is not None:
        _get_experiment_or_404(payload.experiment_id, db)

    if not ALLOWED_STATUS_TRANSITIONS[action.status]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Action {action_id} is finalised (status '{action.status.value}') "
                "and can no longer be modified"
            ),
        )

    new_status = updates.get("status")
    if new_status is not None and new_status != action.status:
        if new_status not in ALLOWED_STATUS_TRANSITIONS[action.status]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Invalid status transition: '{action.status.value}' cannot "
                    f"become '{new_status.value}'"
                ),
            )
        # Finalising: record the end of execution unless the agent explicitly
        # reported finished_at. Never fabricate dates.
        if updates.get("finished_at") is None:
            updates["finished_at"] = utcnow()

    # Validate the merged state (existing + submitted dates, including an
    # automatically recorded finished_at) before mutating anything, so an
    # invalid chronology leaves the action untouched.
    effective_started = updates.get("started_at", action.started_at)
    effective_finished = updates.get("finished_at", action.finished_at)
    _check_chronology(effective_started, effective_finished)

    for field, value in updates.items():
        setattr(action, field, value)
    db.commit()
    db.refresh(action)
    return action


@router.delete(
    "/actions/{action_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a single action (discouraged: actions are historical facts)",
    responses={404: {"description": "Action not found"}},
)
def delete_action(action_id: int, db: Session = Depends(get_db)) -> None:
    action = db.get(Action, action_id)
    if action is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Action {action_id} not found",
        )
    db.delete(action)
    db.commit()
