import asyncio
import json
import time
from typing import Optional, Any
from app.config import settings

# Try real Redis, fall back to in-process dict cache
redis_client = None
_mem_cache: dict = {}  # {key: (value, expires_at)}


async def init_redis():
    global redis_client
    try:
        import redis.asyncio as aioredis
        client = aioredis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=1,  # fail fast
            socket_timeout=1,
        )
        await asyncio.wait_for(client.ping(), timeout=2)
        redis_client = client
        print("Redis connected")
    except Exception as e:
        print(f"Redis unavailable, using in-memory cache")


async def close_redis():
    if redis_client:
        try:
            await redis_client.close()
        except Exception:
            pass


async def cache_get(key: str) -> Optional[Any]:
    if redis_client:
        try:
            val = await redis_client.get(key)
            return json.loads(val) if val else None
        except Exception:
            pass
    # In-memory fallback
    entry = _mem_cache.get(key)
    if entry:
        val, exp = entry
        if exp == 0 or time.time() < exp:
            return val
        del _mem_cache[key]
    return None


async def cache_set(key: str, value: Any, ttl: int = 3600):
    if redis_client:
        try:
            await redis_client.setex(key, ttl, json.dumps(value))
            return
        except Exception:
            pass
    # In-memory fallback
    _mem_cache[key] = (value, time.time() + ttl if ttl else 0)


async def cache_delete(key: str):
    if redis_client:
        try:
            await redis_client.delete(key)
            return
        except Exception:
            pass
    _mem_cache.pop(key, None)
