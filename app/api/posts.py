#libs
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

#app
from app.core.config import settings
from app.crud.post import get_post, get_posts, create_post, update_post, replace_post, delete_post, increment_views
from app.db.cache import get_cached_post, set_cached_post, invalidate_post
from app.db.session import get_db
from app.schemas.post import PostCreate, PostReplace, PostUpdate, PostResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/posts", tags=["posts"])

@router.post("/", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
async def create_post_route(
    data: PostCreate,
    db: AsyncSession = Depends(get_db),
) -> PostResponse:
    return await create_post(db, data)

@router.get("/", response_model=list[PostResponse])
async def get_posts_route(
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
) -> list[PostResponse]:
    return await get_posts(db, limit, skip)

@router.get("/{post_id}", response_model=PostResponse)
async def get_post_route(
    post_id: int,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    # Проверяем кэш — если есть, обновляем счётчик и возвращаем без SELECT всего поста
    cached = await get_cached_post(post_id)
    if cached:
        await increment_views(db, post_id)
        # Отдаём views +1 клиенту, но не перезаписываем кэш —
        # при конкурентных запросах перезапись вызвала бы race condition на счётчике
        response_data = {**cached, "views": cached.get("views", 0) + 1}
        logger.info("cache HIT for post %d", post_id)
        return JSONResponse(content=response_data, headers={"X-Cache": "HIT"})

    # Кэш пуст — идём в PostgreSQL
    post = await get_post(db, post_id)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    # Атомарно инкрементируем счётчик только для существующих постов
    await increment_views(db, post_id)
    await db.refresh(post)  # commit() в increment_views экспайрит объект — обновляем

    # Сохраняем в кэш чтобы следующий запрос был быстрее
    post_data = PostResponse.model_validate(post).model_dump(mode="json")
    await set_cached_post(post_id, post_data, ttl=settings.cache_ttl)
    logger.info("cache MISS for post %d — cached for %ds", post_id, settings.cache_ttl)

    return JSONResponse(content=post_data, headers={"X-Cache": "MISS"})

@router.put("/{post_id}", response_model=PostResponse)
async def replace_post_route(
    post_id: int,
    data: PostReplace,
    db: AsyncSession = Depends(get_db),
) -> PostResponse:
    # PUT — полная замена, оба поля обязательны
    post = await get_post(db, post_id)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    replaced = await replace_post(db, post, data)
    await invalidate_post(post_id)

    return replaced


@router.patch("/{post_id}", response_model=PostResponse)
async def update_post_route(
    post_id: int,
    data: PostUpdate,
    db: AsyncSession = Depends(get_db),
) -> PostResponse:
    # PATCH — частичное обновление, поля опциональны
    post = await get_post(db, post_id)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    updated = await update_post(db, post, data)
    await invalidate_post(post_id)

    return updated

@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post_route(
        post_id: int,
        db: AsyncSession = Depends(get_db)
    ) -> None:
    post = await get_post(db, post_id)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    
    await delete_post(db, post)

    # Пост удален - чистим кэш
    await invalidate_post(post_id)