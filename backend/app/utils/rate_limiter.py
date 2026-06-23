"""Generic rate limiter for managing external API requests across all threads."""

import logging
import threading
import time
from typing import Any

import redis

from app.utils.common import Logger, get_default_logger

# Default logger
logger = get_default_logger(__name__)


class BaseRateLimiter:
    """
    Thread-safe rate limiter using Redis for distributed rate limiting.

    This implementation uses:
    - Token bucket algorithm for smooth rate limiting
    - Redis for distributed state across processes
    - Thread locks for thread safety within a process

    Subclass this for each external API, setting KEY_PREFIX and REQUESTS_PER_MINUTE.
    """

    # Override in subclasses
    KEY_PREFIX: str = "rate_limit"
    REQUESTS_PER_MINUTE: int = 60

    def __init__(
        self,
        redis_client: redis.Redis,
        requests_per_minute: int | None = None,
        logger: Logger | logging.Logger | None = None,
    ):
        """
        Initialize the rate limiter.

        Args:
            redis_client: Redis client for distributed state
            requests_per_minute: Override the class-level default RPM limit
            logger: Optional logger instance (uses default if None)
        """
        self.redis_client = redis_client
        self.key_prefix = self.KEY_PREFIX
        self._local_lock = threading.Lock()
        rpm = (
            requests_per_minute
            if requests_per_minute is not None
            else self.REQUESTS_PER_MINUTE
        )
        self.requests_per_second = rpm / 60.0
        self.token_refill_rate = 1.0 / self.requests_per_second
        self.logger = logger or get_default_logger(__name__)

        # Cache for rate limit headers from API (for monitoring/debugging)
        self._last_headers: dict[str, str | float | None] = {}

    def _check_rate_limit(
        self, token_refill_rate: float, scope: str = "global"
    ) -> tuple[bool, float]:
        """
        Check if a request is allowed under the rate limit.

        Args:
            token_refill_rate: Seconds between token refills
            scope: Scope key to namespace the rate limit (e.g. a user ID).
                Defaults to "global" for a shared limit across all callers.

        Returns:
            Tuple of (allowed, wait_time_if_not_allowed)
        """
        # Return wait time if rate limit hit already
        blocked_until_bytes = self.redis_client.get(
            f"{self.key_prefix}:{scope}:blocked"
        )
        if blocked_until_bytes is not None:
            blocked_until = float(blocked_until_bytes)  # type: ignore[arg-type]
            if time.time() < blocked_until:
                return False, blocked_until - time.time()

        key = f"{self.key_prefix}:{scope}"
        now = time.time()

        # Use Redis pipeline for atomic operations
        pipe = self.redis_client.pipeline()
        pipe.get(f"{key}:last_request")
        result = pipe.execute()
        last_request_str = result[0] if result else None
        last_request = float(last_request_str) if last_request_str else 0

        time_elapsed = now - last_request

        if time_elapsed >= token_refill_rate:
            pipe = self.redis_client.pipeline()
            pipe.set(f"{key}:last_request", now)
            pipe.expire(f"{key}:last_request", 300)  # 5 minute expiry
            pipe.execute()
            return True, 0

        wait_time = token_refill_rate - time_elapsed
        return False, wait_time

    def acquire(self, wait: bool = True, scope: str = "global") -> bool:
        """
        Acquire permission to make a request.

        Args:
            wait: If True, wait until a token is available
            scope: Scope key to namespace the rate limit (e.g. a user ID).
                Defaults to "global" for a shared limit across all callers.

        Returns:
            True if request can proceed, False if rate limited and wait=False
        """
        while True:
            allowed, wait_time = self._check_rate_limit(self.token_refill_rate, scope)
            if allowed:
                return True
            if not wait:
                return False
            time.sleep(min(wait_time, 1.0))  # Cap at 1 second to stay responsive

    def get_wait_time(self, scope: str = "global") -> float:
        """
        Get estimated wait time before next request can be made.

        Args:
            scope: Scope key to check (matches the scope used in acquire)

        Returns:
            Estimated wait time in seconds
        """
        if self._last_headers:
            reset_time = self._last_headers.get("reset")
            if (
                reset_time
                and isinstance(reset_time, int | float)
                and reset_time > time.time()
            ):
                return reset_time - time.time()

        _, wait_time = self._check_rate_limit(self.token_refill_rate, scope)
        return wait_time

    def get_status(self) -> dict[str, Any]:
        """
        Get current rate limiter status for monitoring.

        Returns:
            Dictionary with current status information
        """
        return {
            "key_prefix": self.key_prefix,
            "requests_per_minute": round(self.requests_per_second * 60),
            "wait_time": self.get_wait_time(),
            "last_headers": self._last_headers.copy() if self._last_headers else None,
        }

    def set_cooldown(self, seconds: float = 60, scope: str = "global") -> None:
        """
        Block all requests for the specified duration.
        Should be called when you receive a 429 response from the API.

        Args:
            seconds: Duration to block requests for
            scope: Scope key to apply the cooldown to
        """
        self.redis_client.set(
            f"{self.key_prefix}:{scope}:blocked",
            time.time() + seconds,
            ex=int(seconds) + 10,
        )

    def update_limits_from_headers(self, headers: dict[str, str | None]) -> None:
        """
        Store rate limit headers for monitoring/debugging.

        Args:
            headers: Response headers that may contain rate limit info
        """
        with self._local_lock:
            limit = headers.get("X-RateLimit-Limit") or headers.get("RateLimit-Limit")
            remaining = headers.get("X-RateLimit-Remaining") or headers.get(
                "RateLimit-Remaining"
            )
            reset = headers.get("X-RateLimit-Reset") or headers.get("RateLimit-Reset")
            self._last_headers = {
                "limit": limit,
                "remaining": remaining,
                "reset": reset,
                "updated": time.time(),
            }


class OpenAIRateLimiter(BaseRateLimiter):
    """
    Rate limiter for OpenAI API calls.

    OpenAI default limits vary by tier; this uses a conservative 60 RPM default
    that can be overridden via the requests_per_minute constructor argument.
    """

    KEY_PREFIX = "openai_rate_limit"
    REQUESTS_PER_MINUTE = 60


class CorticoRateLimiter(BaseRateLimiter):
    """
    Thread-safe rate limiter for Cortico API using Redis for distributed rate limiting.

    Fixed rate of 120 requests per minute as per Cortico API limits.
    """

    KEY_PREFIX = "cortico_rate_limit"
    REQUESTS_PER_MINUTE = 120

    def __init__(self, redis_client: redis.Redis, logger: Logger | None = None):
        super().__init__(redis_client=redis_client, logger=logger)
