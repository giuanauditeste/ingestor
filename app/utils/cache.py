# preprocess_service/app/utils/cache.py

import json
import time
import threading
from typing import Any, Optional, Dict
from app.core.config import settings
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

# In-memory cache fallback
_memory_cache: Dict[str, Dict[str, Any]] = {}
_cache_lock = threading.Lock()

try:
    import redis
    redis_client = redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=settings.REDIS_DB,
        password=settings.REDIS_PASSWORD,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5
    )
    # Test connection
    redis_client.ping()
    USE_REDIS = True
    logger.info("Redis cache enabled")
except Exception as e:
    logger.warning(f"Redis not available, using in-memory cache: {e}")
    USE_REDIS = False

def cache_set(key: str, value: Any, expire: int = 3600) -> bool:
    """
    Set a value in cache.
    
    Args:
        key: Cache key
        value: Value to cache
        expire: Expiration time in seconds
    
    Returns:
        True if successful, False otherwise
    """
    try:
        if USE_REDIS:
            serialized_value = json.dumps(value)
            return redis_client.setex(key, expire, serialized_value)
        else:
            with _cache_lock:
                _memory_cache[key] = {
                    "value": value,
                    "expire_at": time.time() + expire
                }
            return True
    except Exception as e:
        logger.error(f"Error setting cache key {key}: {e}")
        return False

def cache_get(key: str) -> Optional[Any]:
    """
    Get a value from cache.
    
    Args:
        key: Cache key
    
    Returns:
        Cached value or None if not found/expired
    """
    try:
        if USE_REDIS:
            value = redis_client.get(key)
            if value is None:
                return None
            return json.loads(value)
        else:
            with _cache_lock:
                if key not in _memory_cache:
                    return None
                
                cache_entry = _memory_cache[key]
                if time.time() > cache_entry["expire_at"]:
                    del _memory_cache[key]
                    return None
                
                return cache_entry["value"]
    except Exception as e:
        logger.error(f"Error getting cache key {key}: {e}")
        return None

def cache_delete(key: str) -> bool:
    """
    Delete a value from cache.
    
    Args:
        key: Cache key
    
    Returns:
        True if successful, False otherwise
    """
    try:
        if USE_REDIS:
            return bool(redis_client.delete(key))
        else:
            with _cache_lock:
                if key in _memory_cache:
                    del _memory_cache[key]
                    return True
                return False
    except Exception as e:
        logger.error(f"Error deleting cache key {key}: {e}")
        return False

def cache_exists(key: str) -> bool:
    """
    Check if a key exists in cache.
    
    Args:
        key: Cache key
    
    Returns:
        True if key exists and not expired, False otherwise
    """
    try:
        if USE_REDIS:
            return bool(redis_client.exists(key))
        else:
            with _cache_lock:
                if key not in _memory_cache:
                    return False
                
                cache_entry = _memory_cache[key]
                if time.time() > cache_entry["expire_at"]:
                    del _memory_cache[key]
                    return False
                
                return True
    except Exception as e:
        logger.error(f"Error checking cache key {key}: {e}")
        return False

def cache_incr(key: str, amount: int = 1) -> Optional[int]:
    """
    Increment a numeric value in cache.
    
    Args:
        key: Cache key
        amount: Amount to increment
    
    Returns:
        New value or None if error
    """
    try:
        if USE_REDIS:
            return redis_client.incr(key, amount)
        else:
            with _cache_lock:
                current_value = cache_get(key) or 0
                new_value = current_value + amount
                cache_set(key, new_value, expire=3600)  # Default 1 hour
                return new_value
    except Exception as e:
        logger.error(f"Error incrementing cache key {key}: {e}")
        return None

def cache_clear() -> bool:
    """
    Clear all cache entries.
    
    Returns:
        True if successful, False otherwise
    """
    try:
        if USE_REDIS:
            redis_client.flushdb()
            return True
        else:
            with _cache_lock:
                _memory_cache.clear()
                return True
    except Exception as e:
        logger.error(f"Error clearing cache: {e}")
        return False

def cache_stats() -> Dict[str, Any]:
    """
    Get cache statistics.
    
    Returns:
        Dictionary with cache statistics
    """
    try:
        if USE_REDIS:
            info = redis_client.info()
            return {
                "type": "redis",
                "connected_clients": info.get("connected_clients", 0),
                "used_memory_human": info.get("used_memory_human", "0B"),
                "keyspace_hits": info.get("keyspace_hits", 0),
                "keyspace_misses": info.get("keyspace_misses", 0),
                "total_commands_processed": info.get("total_commands_processed", 0)
            }
        else:
            with _cache_lock:
                # Clean expired entries
                current_time = time.time()
                expired_keys = [
                    key for key, entry in _memory_cache.items()
                    if current_time > entry["expire_at"]
                ]
                for key in expired_keys:
                    del _memory_cache[key]
                
                return {
                    "type": "memory",
                    "total_keys": len(_memory_cache),
                    "memory_usage": "N/A"
                }
    except Exception as e:
        logger.error(f"Error getting cache stats: {e}")
        return {"type": "unknown", "error": str(e)}

# Cache decorator for functions
def cached(expire: int = 3600, key_prefix: str = ""):
    """
    Decorator to cache function results.
    
    Args:
        expire: Cache expiration time in seconds
        key_prefix: Prefix for cache keys
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            # Generate cache key
            cache_key = f"{key_prefix}:{func.__name__}:{hash(str(args) + str(sorted(kwargs.items())))}"
            
            # Try to get from cache
            cached_result = cache_get(cache_key)
            if cached_result is not None:
                logger.debug(f"Cache hit for {cache_key}")
                return cached_result
            
            # Execute function and cache result
            result = func(*args, **kwargs)
            cache_set(cache_key, result, expire)
            logger.debug(f"Cache miss for {cache_key}, cached result")
            
            return result
        return wrapper
    return decorator

# Cache decorator for async functions
def async_cached(expire: int = 3600, key_prefix: str = ""):
    """
    Decorator to cache async function results.
    
    Args:
        expire: Cache expiration time in seconds
        key_prefix: Prefix for cache keys
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Generate cache key
            cache_key = f"{key_prefix}:{func.__name__}:{hash(str(args) + str(sorted(kwargs.items())))}"
            
            # Try to get from cache
            cached_result = cache_get(cache_key)
            if cached_result is not None:
                logger.debug(f"Cache hit for {cache_key}")
                return cached_result
            
            # Execute function and cache result
            result = await func(*args, **kwargs)
            cache_set(cache_key, result, expire)
            logger.debug(f"Cache miss for {cache_key}, cached result")
            
            return result
        return wrapper
    return decorator 