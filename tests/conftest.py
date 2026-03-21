#libs
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import text, NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from redis.asyncio import Redis

#app
import app.db.cache as cache
from app.core.config import settings
from app.db.session import get_db
from server.main import app


pytest_plugins = ["pytest_asyncio"]

_url_parts = settings.database_url.rsplit("/", 1)
TEST_DATABASE_URL = _url_parts[0] + "/blog_test"

@pytest_asyncio.fixture(scope="session")
async def engine():
    # NullPool — каждый раз новое соединение, без пула. Нужно для тестов
    eng = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with eng.begin() as conn:
        from app.models.base import Base
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()

@pytest_asyncio.fixture(scope="function")
async def db(engine):
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        # TRUNCATE вместо rollback — CRUD делает commit() внутри, rollback не работает
        await session.execute(text("TRUNCATE TABLE posts RESTART IDENTITY CASCADE"))
        await session.commit()

@pytest_asyncio.fixture(scope="function")
async def redis():
    r = Redis.from_url(settings.redis_url, decode_responses=True)
    await r.flushdb()  # чистим Redis перед каждым тестом
    yield r
    await r.flushdb()  # чистим после
    await r.aclose()

@pytest_asyncio.fixture(scope="function")
async def client(db, redis):
    app.dependency_overrides[get_db] = lambda: db
    cache.redis_client = redis

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()