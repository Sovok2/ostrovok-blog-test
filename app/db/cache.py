import json
from redis.asyncio import Redis

redis_client: Redis | None = None

CACHE_PREFIX = "post:"

async def get_cached_post(post_id: int) -> dict | None:
    if redis_client is None:
        return None
    
    # Получить закэшированный пост
    try:
        data = await redis_client.get(f"{CACHE_PREFIX}{post_id}")
        if data is None:
            return None
        return json.loads(data)
    except Exception:
        return None
    
async def set_cached_post(post_id: int, data: dict, ttl: int) -> None:
    if redis_client is None:
        return None
    
    # Закэшировать пост на определенное время
    try:
        await redis_client.setex(
            f"{CACHE_PREFIX}{post_id}",
            ttl,
            json.dumps(data, default=str)
        )
    # Если не смогли закэшировать, ничего страшного, след запрос пойдет в БД
    except Exception:
        pass

async def invalidate_post(post_id: int) -> None:
    if redis_client is None:
        return None
    
    # Удаляем пост из кэша
    try:
        await redis_client.delete(f"{CACHE_PREFIX}{post_id}")
    except Exception:
        pass