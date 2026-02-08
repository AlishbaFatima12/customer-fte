"""Rate limiter middleware using in-memory token bucket.

Configurable per-endpoint rate limiting.
"""

import asyncio
import time
from collections import defaultdict
from typing import Callable, Dict, Optional

from fastapi import HTTPException, Request, status
from starlette.middleware.base import BaseHTTPMiddleware

from src.config import settings


class TokenBucket:
    """Token bucket for rate limiting."""

    def __init__(self, rate: float, capacity: int):
        """
        Initialize token bucket.

        Args:
            rate: Tokens added per second
            capacity: Maximum tokens in bucket
        """
        self.rate = rate
        self.capacity = capacity
        self.tokens = capacity
        self.last_update = time.monotonic()
        self._lock = asyncio.Lock()

    async def consume(self, tokens: int = 1) -> bool:
        """
        Attempt to consume tokens.

        Returns True if tokens were consumed, False if rate limited.
        """
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_update
            self.last_update = now

            # Add tokens based on elapsed time
            self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)

            if self.tokens >= tokens:
                self.tokens -= tokens
                return True
            return False

    @property
    def wait_time(self) -> float:
        """Estimated wait time until a token is available."""
        if self.tokens >= 1:
            return 0
        return (1 - self.tokens) / self.rate


class RateLimiter:
    """Rate limiter with per-client tracking."""

    def __init__(
        self,
        requests_per_period: int = 100,
        period_seconds: int = 60,
    ):
        """
        Initialize rate limiter.

        Args:
            requests_per_period: Max requests allowed per period
            period_seconds: Length of period in seconds
        """
        self.rate = requests_per_period / period_seconds
        self.capacity = requests_per_period
        self.buckets: Dict[str, TokenBucket] = defaultdict(
            lambda: TokenBucket(self.rate, self.capacity)
        )
        self._cleanup_interval = 300  # 5 minutes
        self._last_cleanup = time.monotonic()

    def _get_client_id(self, request: Request) -> str:
        """Extract client identifier from request."""
        # Use X-Forwarded-For if behind proxy, otherwise use client host
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def is_allowed(self, request: Request) -> bool:
        """Check if request is allowed."""
        client_id = self._get_client_id(request)
        bucket = self.buckets[client_id]

        # Periodic cleanup of old buckets
        now = time.monotonic()
        if now - self._last_cleanup > self._cleanup_interval:
            await self._cleanup()
            self._last_cleanup = now

        return await bucket.consume()

    async def _cleanup(self) -> None:
        """Remove stale buckets to prevent memory leaks."""
        now = time.monotonic()
        stale_keys = [
            key
            for key, bucket in self.buckets.items()
            if now - bucket.last_update > 3600  # 1 hour
        ]
        for key in stale_keys:
            del self.buckets[key]


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for rate limiting."""

    def __init__(
        self,
        app,
        requests_per_period: Optional[int] = None,
        period_seconds: Optional[int] = None,
        exclude_paths: Optional[list] = None,
    ):
        super().__init__(app)
        self.limiter = RateLimiter(
            requests_per_period=requests_per_period or settings.api_rate_limit_requests,
            period_seconds=period_seconds or settings.api_rate_limit_period,
        )
        self.exclude_paths = exclude_paths or ["/health", "/health/ready", "/docs", "/redoc", "/openapi.json"]

    async def dispatch(self, request: Request, call_next: Callable):
        """Process request with rate limiting."""
        # Skip rate limiting for excluded paths
        if any(request.url.path.startswith(path) for path in self.exclude_paths):
            return await call_next(request)

        if not await self.limiter.is_allowed(request):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again later.",
                headers={
                    "Retry-After": str(int(self.limiter.buckets[
                        self.limiter._get_client_id(request)
                    ].wait_time) + 1)
                },
            )

        return await call_next(request)


# Global rate limiter instance
rate_limiter = RateLimiter(
    requests_per_period=settings.api_rate_limit_requests,
    period_seconds=settings.api_rate_limit_period,
)
