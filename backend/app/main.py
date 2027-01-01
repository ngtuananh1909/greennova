"""FastAPI application factory for GreenNova Meet & HopRo."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import close_http_client
from app.core.config import Settings, get_settings
from app.core.deps import get_db, get_redis
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.session import dispose_engine, init_engine
from app.routers.v1.core import router as core_v1_router
from app.routers.v1.hopro import router as hopro_v1_router
from app.routers.ws import router as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Initialize DB pool and Redis client on startup; dispose cleanly on shutdown."""
    settings: Settings = get_settings()
    init_engine(settings)
    app.state.redis = Redis.from_url(settings.effective_session_redis_url, decode_responses=False)
    try:
        yield
    finally:
        redis_client: Redis | None = getattr(app.state, "redis", None)
        if redis_client is not None:
            await redis_client.aclose()
        await close_http_client()
        await dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the GreenNova FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.LOG_LEVEL)

    app = FastAPI(
        title=cfg.APP_TITLE,
        version=cfg.APP_VERSION,
        openapi_url=f"{cfg.api_prefix}/openapi.json",
        docs_url=f"{cfg.api_prefix}/swagger/",
        redoc_url=f"{cfg.api_prefix}/redoc/",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    @app.get("/healthz", tags=["ops"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["ops"])
    async def readyz(
        db: AsyncSession = Depends(get_db),
        redis: Redis = Depends(get_redis),
    ) -> JSONResponse:
        checks: dict[str, str] = {"database": "error", "redis": "error"}
        try:
            await db.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception:  # noqa: S110
            pass
        try:
            if await redis.ping():
                checks["redis"] = "ok"
        except Exception:  # noqa: S110
            pass

        all_ok = all(v == "ok" for v in checks.values())
        return JSONResponse(
            content={"status": "ok" if all_ok else "degraded", "checks": checks},
            status_code=(
                status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE
            ),
        )

    app.include_router(core_v1_router, prefix=cfg.api_prefix)
    app.include_router(hopro_v1_router, prefix=f"{cfg.api_prefix}/hopro")
    app.include_router(ws_router)
    return app


app = create_app()
