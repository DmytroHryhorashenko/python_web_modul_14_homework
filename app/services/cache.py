import json

import redis

from app.config import settings

redis_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)


def get_cached_user(user_id: int) -> dict | None:
    try:
        payload = redis_client.get(f"user:{user_id}")
    except redis.RedisError:
        return None
    if not payload:
        return None
    return json.loads(payload)


def set_cached_user(user: dict) -> None:
    try:
        redis_client.setex(
            f"user:{user['id']}",
            settings.user_cache_ttl_seconds,
            json.dumps(user),
        )
    except redis.RedisError:
        return None


def clear_cached_user(user_id: int) -> None:
    try:
        redis_client.delete(f"user:{user_id}")
    except redis.RedisError:
        return None
