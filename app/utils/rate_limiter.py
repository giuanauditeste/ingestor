# preprocess_service/app/utils/rate_limiter.py

import time
import functools
from typing import Optional, Callable
from fastapi import HTTPException, status, Request
from app.utils.logger import setup_logger
from app.utils.cache import cache_get, cache_set, cache_incr

logger = setup_logger(__name__)

class RateLimiter:
    """Rate limiter implementation using cache."""
    
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
    
    def is_allowed(self, key: str) -> bool:
        """Check if request is allowed."""
        current_time = int(time.time())
        window_start = current_time - self.window_seconds
        
        # Get current count
        count = cache_get(f"rate_limit:{key}") or 0
        
        # Check if we're in a new window
        last_reset = cache_get(f"rate_limit_reset:{key}")
        if last_reset is None or last_reset < window_start:
            # Reset counter for new window
            cache_set(f"rate_limit:{key}", 1, expire=self.window_seconds)
            cache_set(f"rate_limit_reset:{key}", current_time, expire=self.window_seconds)
            return True
        
        # Check if limit exceeded
        if count >= self.max_requests:
            return False
        
        # Increment counter
        cache_incr(f"rate_limit:{key}")
        return True
    
    def get_remaining(self, key: str) -> int:
        """Get remaining requests allowed."""
        count = cache_get(f"rate_limit:{key}") or 0
        return max(0, self.max_requests - count)
    
    def get_reset_time(self, key: str) -> int:
        """Get time when rate limit resets."""
        last_reset = cache_get(f"rate_limit_reset:{key}")
        if last_reset is None:
            return int(time.time())
        return last_reset + self.window_seconds

def get_client_ip(request: Request) -> str:
    """Extract client IP from request."""
    # Try to get real IP from headers (for proxy/load balancer scenarios)
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    
    return request.client.host if request.client else "unknown"

def rate_limit(max_requests: int, window_seconds: int, key_func: Optional[Callable] = None):
    """
    Rate limiting decorator.
    
    Args:
        max_requests: Maximum number of requests allowed
        window_seconds: Time window in seconds
        key_func: Function to generate rate limit key (defaults to client IP)
    """
    limiter = RateLimiter(max_requests, window_seconds)
    
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract request object
            request = None
            for arg in args:
                if hasattr(arg, 'headers') and hasattr(arg, 'client'):
                    request = arg
                    break
            
            if not request:
                # If no request found, allow the call (for testing)
                logger.warning("Rate limiting enabled but no request object found")
                return await func(*args, **kwargs)
            
            # Generate rate limit key
            if key_func:
                key = key_func(request)
            else:
                client_ip = get_client_ip(request)
                key = f"ip:{client_ip}:{func.__name__}"
            
            # Check rate limit
            if not limiter.is_allowed(key):
                remaining_time = limiter.get_reset_time(key) - int(time.time())
                logger.warning(f"Rate limit exceeded for key: {key}")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={
                        "error": "Rate limit exceeded",
                        "retry_after": remaining_time,
                        "limit": max_requests,
                        "window": window_seconds
                    },
                    headers={
                        "X-RateLimit-Limit": str(max_requests),
                        "X-RateLimit-Remaining": str(limiter.get_remaining(key)),
                        "X-RateLimit-Reset": str(limiter.get_reset_time(key)),
                        "Retry-After": str(remaining_time)
                    }
                )
            
            # Add rate limit headers to response
            response = await func(*args, **kwargs)
            
            # Note: In a real implementation, you'd need to modify the response object
            # to add headers. This is a simplified version.
            
            return response
        
        return wrapper
    return decorator

def user_rate_limit(max_requests: int, window_seconds: int):
    """Rate limiting based on user ID (requires authentication)."""
    def key_func(request: Request) -> str:
        # This would need to be modified to work with the actual auth system
        # For now, we'll use IP as fallback
        client_ip = get_client_ip(request)
        return f"user:{client_ip}:{request.url.path}"
    
    return rate_limit(max_requests, window_seconds, key_func)

# Predefined rate limit configurations
RATE_LIMITS = {
    "strict": (5, 60),      # 5 requests per minute
    "normal": (20, 60),     # 20 requests per minute
    "relaxed": (100, 60),   # 100 requests per minute
    "estimation": (10, 60), # 10 estimation requests per minute
    "trigger": (5, 60),     # 5 trigger requests per minute
}

# Convenience decorators
def strict_rate_limit(func):
    """Apply strict rate limiting (5 req/min)."""
    return rate_limit(*RATE_LIMITS["strict"])(func)

def normal_rate_limit(func):
    """Apply normal rate limiting (20 req/min)."""
    return rate_limit(*RATE_LIMITS["normal"])(func)

def relaxed_rate_limit(func):
    """Apply relaxed rate limiting (100 req/min)."""
    return rate_limit(*RATE_LIMITS["relaxed"])(func)

def estimation_rate_limit(func):
    """Apply rate limiting for estimation endpoints (10 req/min)."""
    return rate_limit(*RATE_LIMITS["estimation"])(func)

def trigger_rate_limit(func):
    """Apply rate limiting for trigger endpoints (5 req/min)."""
    return rate_limit(*RATE_LIMITS["trigger"])(func) 