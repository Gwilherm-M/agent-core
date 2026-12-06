from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.endpoints.actions import list_actions_response
from app.db.session import get_db
from app.models.agent import utcnow
from app.models.experiment import (
    ALLOWED_EXPERIMENT_TRANSITIONS,
    Experiment,
    ExperimentStatus,
)
from app.schemas.action import ActionListResponse
from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentListResponse,
    ExperimentResponse,
    ExperimentUpdate,
)

router = APIRouter(prefix="/experiments", tags=["experiments"])


def _get_experiment_or_404(experiment_id: int, db: Session) -> Experiment:
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} not found",
        )
    return experiment


def _naive(dt: datetime | None) -> datetime | None:
    # SQLite stores datetimes without timezone info; compare on the naive part.
    return dt.replace(tzinfo=None) if dt is not None else None


def _check_date_coherence(experiment: Experiment) -> None:
    started = _naive(experiment.started_at)
    ended = _naive(experiment.ended_at)
    if started and ended and started > ended:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="started_at must be earlier than or equal to ended_at",
        )


@router.post(
    "",
    response_model=ExperimentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an experiment",
    responses={409: {"description": "Experiment name already exists"}},
)
def create_experiment(
    payload: ExperimentCreate, db: Session = Depends(get_db)
) -> Experiment:
    if payload.status not in (None, ExperimentStatus.draft, ExperimentStatus.running):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A new experiment must start as 'draft' or 'running'",
        )
    experiment = Experiment(
        name=payload.name,
        description=payload.description,
        config=payload.config,
        status=payload.status or ExperimentStatus.draft,
        started_at=payload.started_at,
    )
    if experiment.status == ExperimentStatus.running and experiment.started_at is None:
        experiment.started_at = utcnow()
    db.add(experiment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Experiment name '{payload.name}' already exists",
        )
    db.refresh(experiment)
    return experiment


@router.get(
    "",
    response_model=ExperimentListResponse,
    summary="List experiments",
)
def list_experiments(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> ExperimentListResponse:
    limit = min(limit, 100)
    total = db.scalar(select(func.count(Experiment.id))) or 0
    experiments = db.scalars(
        select(Experiment).order_by(Experiment.id).offset(skip).limit(limit)
    ).all()
    return ExperimentListResponse(
        total=total, skip=skip, limit=limit, items=list(experiments)
    )


@router.get(
    "/{experiment_id}",
    response_model=ExperimentResponse,
    summary="Get an experiment by id",
    responses={404: {"description": "Experiment not found"}},
)
def get_experiment(experiment_id: int, db: Session = Depends(get_db)) -> Experiment:
    return _get_experiment_or_404(experiment_id, db)


@router.patch(
    "/{experiment_id}",
    response_model=ExperimentResponse,
    summary="Update an experiment (metadata and status transitions)",
    responses={
        404: {"description": "Experiment not found"},
        409: {"description": "Invalid status transition or name already exists"},
    },
)
def update_experiment(
    experiment_id: int, payload: ExperimentUpdate, db: Session = Depends(get_db)
) -> Experiment:
    experiment = _get_experiment_or_404(experiment_id, db)
    updates = payload.model_dump(exclude_unset=True)

    new_status = updates.get("status")
    if new_status is not None and new_status != experiment.status:
        if new_status not in ALLOWED_EXPERIMENT_TRANSITIONS[experiment.status]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Invalid status transition: '{experiment.status.value}' "
                    f"cannot become '{new_status.value}'"
                ),
            )
        if new_status == ExperimentStatus.running and updates.get("started_at") is None and experiment.started_at is None:
            experiment.started_at = utcnow()
        if new_status == ExperimentStatus.completed and updates.get("ended_at") is None and experiment.ended_at is None:
            experiment.ended_at = utcnow()

    for field, value in updates.items():
        setattr(experiment, field, value)
    _check_date_coherence(experiment)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Experiment name '{payload.name}' already exists",
        )
    db.refresh(experiment)
    return experiment


@router.delete(
    "/{experiment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an experiment (its actions are preserved, detached)",
    responses={404: {"description": "Experiment not found"}},
)
def delete_experiment(experiment_id: int, db: Session = Depends(get_db)) -> None:
    experiment = _get_experiment_or_404(experiment_id, db)
    db.delete(experiment)
    db.commit()


@router.get(
    "/{experiment_id}/actions",
    response_model=ActionListResponse,
    summary="List the actions recorded under an experiment",
    responses={404: {"description": "Experiment not found"}},
)
def list_experiment_actions(
    experiment_id: int,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> ActionListResponse:
    _get_experiment_or_404(experiment_id, db)
    return list_actions_response(
        db, skip=skip, limit=limit, experiment_id=experiment_id
    )
