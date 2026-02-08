"""Database connection pool using asyncpg.

Provides async connection pool with startup/shutdown lifecycle management.
"""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

import asyncpg
from asyncpg import Pool, Connection

from src.config import settings


class DatabasePool:
    """Manages asyncpg connection pool lifecycle."""

    _pool: Optional[Pool] = None
    _lock: asyncio.Lock = asyncio.Lock()

    @classmethod
    async def create_pool(cls) -> Pool:
        """Create and return the connection pool.

        Thread-safe singleton pattern for pool creation.
        """
        if cls._pool is not None:
            return cls._pool

        async with cls._lock:
            # Double-check after acquiring lock
            if cls._pool is not None:
                return cls._pool

            cls._pool = await asyncpg.create_pool(
                dsn=settings.database_url,
                min_size=settings.database_min_pool_size,
                max_size=settings.database_max_pool_size,
                command_timeout=60,
                server_settings={
                    "application_name": settings.app_name,
                },
            )
            return cls._pool

    @classmethod
    async def close_pool(cls) -> None:
        """Close the connection pool gracefully."""
        if cls._pool is not None:
            await cls._pool.close()
            cls._pool = None

    @classmethod
    async def get_pool(cls) -> Pool:
        """Get the existing pool or create one if it doesn't exist."""
        if cls._pool is None:
            return await cls.create_pool()
        return cls._pool

    @classmethod
    @asynccontextmanager
    async def acquire(cls) -> AsyncGenerator[Connection, None]:
        """Acquire a connection from the pool.

        Usage:
            async with DatabasePool.acquire() as conn:
                result = await conn.fetch("SELECT * FROM users")
        """
        pool = await cls.get_pool()
        async with pool.acquire() as connection:
            yield connection

    @classmethod
    async def execute(cls, query: str, *args) -> str:
        """Execute a query and return the status string."""
        async with cls.acquire() as conn:
            return await conn.execute(query, *args)

    @classmethod
    async def fetch(cls, query: str, *args) -> list:
        """Execute a query and return all rows."""
        async with cls.acquire() as conn:
            return await conn.fetch(query, *args)

    @classmethod
    async def fetchrow(cls, query: str, *args) -> Optional[asyncpg.Record]:
        """Execute a query and return a single row."""
        async with cls.acquire() as conn:
            return await conn.fetchrow(query, *args)

    @classmethod
    async def fetchval(cls, query: str, *args):
        """Execute a query and return a single value."""
        async with cls.acquire() as conn:
            return await conn.fetchval(query, *args)

    @classmethod
    async def health_check(cls) -> bool:
        """Check database connectivity."""
        try:
            result = await cls.fetchval("SELECT 1")
            return result == 1
        except Exception:
            return False


# Convenience functions for module-level access
async def get_pool() -> Pool:
    """Get the database connection pool."""
    return await DatabasePool.get_pool()


async def startup() -> None:
    """Initialize the database pool on application startup."""
    await DatabasePool.create_pool()


async def shutdown() -> None:
    """Close the database pool on application shutdown."""
    await DatabasePool.close_pool()


@asynccontextmanager
async def get_connection() -> AsyncGenerator[Connection, None]:
    """Get a database connection from the pool."""
    async with DatabasePool.acquire() as conn:
        yield conn
