import logging

import redis.asyncio as redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from src.config import Settings
from src.services.cache.client import CacheClient

logger = logging.getLogger(__name__)


async def make_redis_client(settings: Settings) -> redis.Redis:
    """Create Redis client with connection pooling."""
    redis_settings = settings.redis

    try:
        client = redis.Redis(
            host=redis_settings.host,
            port=redis_settings.port,
            password=redis_settings.password if redis_settings.password else None,
            db=redis_settings.db,
            decode_responses=redis_settings.decode_responses,
            socket_timeout=min(redis_settings.socket_timeout, 2),
            socket_connect_timeout=min(redis_settings.socket_connect_timeout, 2),
            max_connections=20,
            retry_on_timeout=False,
            retry=Retry(NoBackoff(), 0),
        )

        # Test connection
        await client.ping()
        logger.info(f"Connected to Redis at {redis_settings.host}:{redis_settings.port}")
        return client

    except redis.ConnectionError as e:
        await client.aclose()
        logger.error(f"Failed to connect to Redis: {e}")
        raise
    except Exception as e:
        if "client" in locals():
            await client.aclose()
        logger.error(f"Unexpected error creating Redis client: {e}")
        raise


async def make_cache_client(settings: Settings) -> CacheClient:
    """Create exact match cache client."""
    try:
        redis_client = await make_redis_client(settings)
        cache_client = CacheClient(redis_client, settings.redis)
        logger.info("Exact match cache client created successfully")
        return cache_client
    except Exception as e:
        logger.error(f"Failed to create cache client: {e}")
        return None
