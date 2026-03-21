#libs
import logging
from contextlib import asynccontextmanager
from redis.asyncio import Redis
from sqlalchemy import text
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

#app
import app.db.cache as cache
from app.core.config import settings
from app.core.logging import setup_logging
from app.api.posts import router as posts_router
from app.db.session import AsyncSessionLocal

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    # Старт — инициализируем Redis клиент
    cache.redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    logger.info("Redis connected")
    yield
    # Остановка — закрываем соединение
    await cache.redis_client.aclose()
    logger.info("Redis disconnected")


app = FastAPI(title="ostrovok-blog-api", lifespan=lifespan)
app.include_router(posts_router)


@app.get("/health", tags=["system"])
async def health_check():
    """Проверка состояния сервиса — БД и Redis."""
    status = {"db": "ok", "redis": "ok"}

    # Проверяем PostgreSQL
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        status["db"] = "unavailable"

    # Проверяем Redis
    try:
        await cache.redis_client.ping()
    except Exception:
        status["redis"] = "unavailable"

    is_healthy = all(v == "ok" for v in status.values())
    return JSONResponse(
        content={"status": "ok" if is_healthy else "degraded", **status},
        status_code=200 if is_healthy else 503,
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Ловим все необработанные исключения — логируем и возвращаем 500."""
    logger.error("Unhandled error on %s %s: %s", request.method, request.url, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
