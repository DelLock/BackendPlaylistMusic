"""Redis: кэш тяжёлого запроса и канал событий для брокера.
Если Redis не настроен или недоступен, сервис продолжает работать без кэша и без событий."""
import json
import logging
import os
from typing import Optional

import redis
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("api")

REDIS_URL = os.getenv("REDIS_URL", "")
STATS_KEY = "cache:playlists:stats"
STATS_TTL_SECONDS = 60
EVENTS_CHANNEL = "playlist-events"

_client: Optional[redis.Redis] = None


def _redis() -> Optional[redis.Redis]:
    global _client
    if not REDIS_URL:
        return None
    if _client is None:
        # короткие таймауты: недоступный Redis не должен подвешивать запросы
        _client = redis.Redis.from_url(
            REDIS_URL, decode_responses=True, socket_connect_timeout=0.5, socket_timeout=0.5
        )
    return _client


def get_cached(key: str) -> Optional[str]:
    client = _redis()
    if client is None:
        return None
    try:
        return client.get(key)
    except (redis.RedisError, OSError) as exc:
        logger.warning("redis get failed: %s", exc)
        return None


def set_cached(key: str, value: str, ttl_seconds: int) -> None:
    client = _redis()
    if client is None:
        return
    try:
        client.set(key, value, ex=ttl_seconds)
    except (redis.RedisError, OSError) as exc:
        logger.warning("redis set failed: %s", exc)


def delete_cached(key: str) -> None:
    client = _redis()
    if client is None:
        return
    try:
        client.delete(key)
    except (redis.RedisError, OSError) as exc:
        logger.warning("redis delete failed: %s", exc)


def publish_event(event: dict) -> None:
    """Кладёт событие в канал, его читает отдельный сервис notifier."""
    client = _redis()
    if client is None:
        return
    try:
        client.publish(EVENTS_CHANNEL, json.dumps(event, ensure_ascii=False))
    except (redis.RedisError, OSError) as exc:
        logger.warning("redis publish failed: %s", exc)
