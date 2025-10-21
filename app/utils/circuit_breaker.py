# preprocess_service/app/utils/circuit_breaker.py

import time
import functools
from typing import Type, Union, Tuple
from enum import Enum
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

class CircuitState(Enum):
    CLOSED = "CLOSED"      # Normal operation
    OPEN = "OPEN"          # Circuit is open, calls fail fast
    HALF_OPEN = "HALF_OPEN"  # Testing if service is back

class CircuitBreaker:
    """
    Circuit Breaker pattern implementation to prevent cascading failures.
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: Union[Type[Exception], Tuple[Type[Exception], ...]] = Exception,
        name: str = "default"
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.name = name
        
        # State management
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time = None
        self._success_count = 0
        
        # Statistics
        self._total_calls = 0
        self._total_failures = 0
        self._total_successes = 0
    
    def __call__(self, func):
        """Decorator to wrap functions with circuit breaker."""
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            return self.call(func, *args, **kwargs)
        return wrapper
    
    def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        self._total_calls += 1
        
        # Check circuit state
        if self._state == CircuitState.OPEN:
            if self._should_attempt_reset():
                logger.info(f"[CIRCUIT_BREAKER] {self.name}: Attempting to reset circuit")
                self._state = CircuitState.HALF_OPEN
            else:
                logger.warning(f"[CIRCUIT_BREAKER] {self.name}: Circuit is OPEN, failing fast")
                raise Exception(f"Circuit breaker is OPEN for {self.name}")
        
        # Execute function
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except self.expected_exception as e:
            self._on_failure()
            raise
        except Exception as e:
            # Unexpected exception, don't count towards circuit breaker
            logger.error(f"[CIRCUIT_BREAKER] {self.name}: Unexpected exception: {e}")
            raise
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        if self._last_failure_time is None:
            return True
        return time.time() - self._last_failure_time >= self.recovery_timeout
    
    def _on_success(self):
        """Handle successful call."""
        self._success_count += 1
        self._total_successes += 1
        
        if self._state == CircuitState.HALF_OPEN:
            logger.info(f"[CIRCUIT_BREAKER] {self.name}: Success in HALF_OPEN state, closing circuit")
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._success_count = 0
        
        logger.debug(f"[CIRCUIT_BREAKER] {self.name}: Success (state: {self._state.value})")
    
    def _on_failure(self):
        """Handle failed call."""
        self._failure_count += 1
        self._total_failures += 1
        self._last_failure_time = time.time()
        
        if self._state == CircuitState.CLOSED and self._failure_count >= self.failure_threshold:
            logger.warning(f"[CIRCUIT_BREAKER] {self.name}: Failure threshold reached, opening circuit")
            self._state = CircuitState.OPEN
        elif self._state == CircuitState.HALF_OPEN:
            logger.warning(f"[CIRCUIT_BREAKER] {self.name}: Failure in HALF_OPEN state, reopening circuit")
            self._state = CircuitState.OPEN
        
        logger.debug(f"[CIRCUIT_BREAKER] {self.name}: Failure (state: {self._state.value}, count: {self._failure_count})")
    
    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        return self._state
    
    @property
    def failure_count(self) -> int:
        """Get current failure count."""
        return self._failure_count
    
    @property
    def success_count(self) -> int:
        """Get current success count."""
        return self._success_count
    
    @property
    def total_calls(self) -> int:
        """Get total number of calls."""
        return self._total_calls
    
    @property
    def total_failures(self) -> int:
        """Get total number of failures."""
        return self._total_failures
    
    @property
    def total_successes(self) -> int:
        """Get total number of successes."""
        return self._total_successes
    
    def reset(self):
        """Manually reset the circuit breaker."""
        logger.info(f"[CIRCUIT_BREAKER] {self.name}: Manual reset")
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time = None
    
    def get_stats(self) -> dict:
        """Get circuit breaker statistics."""
        return {
            "name": self.name,
            "state": self._state.value,
            "failure_count": self._failure_count,
            "success_count": self._success_count,
            "total_calls": self._total_calls,
            "total_failures": self._total_failures,
            "total_successes": self._total_successes,
            "last_failure_time": self._last_failure_time,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout
        } 