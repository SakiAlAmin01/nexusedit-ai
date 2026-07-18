"""
Redis connection factory.

Per the Technology Stack Justification, Redis serves as both the cache layer
and the queue broker. This module provides the single shared async client;
concrete cache/queue/rate-limit adapters (added in later phases) depend on
this rather than constructing their own connections.
"""

from redis.asyncio import Redis

from src.config.settings import get_settings

_redis_client: Redis | None = None


def get_redis_client() -> Redis:
    """Returns the process-wide async Redis client, creating it on first use.

    Returns:
        A connected redis.asyncio.Redis instance.
    """
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


async def check_redis_connection() -> bool:
    """Verifies Redis connectivity via a PING round-trip.

    Returns:
        True if Redis responded successfully, False otherwise.
    """
    try:
        client = get_redis_client()
        return await client.ping()
    except Exception:
        return False
