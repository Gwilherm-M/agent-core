import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import inspect

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.db.session import get_engine

# Single logging configuration for the application (uvicorn configures its
# own loggers separately).
logging.basicConfig(
    level=get_settings().log_level.upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("agent_core")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # The schema is managed exclusively by Alembic migrations
    # (alembic revision --autogenerate && alembic upgrade head).
    engine = get_engine()
    if not inspect(engine).has_table("agents"):
        logger.warning(
            "Database schema not found; run 'alembic upgrade head' before "
            "using the API."
        )
    yield


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description=(
        "REST API to register AI agents and record every action they perform "
        "(type, status, input/output payloads, errors, duration)."
    ),
    version="0.1.0",
    debug=settings.debug,
    lifespan=lifespan,
)

app.include_router(api_router, prefix="/api/v1")


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Log the full traceback server-side (route identified), but never leak
    # internal details (stack traces, SQL) to API clients.
    logger.exception(
        "Unhandled exception on %s %s", request.method, request.url.path
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=jsonable_encoder({"detail": "Internal server error"}),
    )


@app.get("/", tags=["health"], include_in_schema=False)
def health_check() -> dict[str, str]:
    return {"status": "ok"}
