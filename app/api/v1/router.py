from fastapi import APIRouter

from app.api.v1.endpoints import actions, admin, agents, experiments

api_router = APIRouter()
api_router.include_router(agents.router)
api_router.include_router(actions.router)
api_router.include_router(experiments.router)
api_router.include_router(admin.router)
