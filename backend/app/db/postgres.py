import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

_POSTGRES_SCHEMES = {
    "postgres",
    "postgresql",
    "postgresql+psycopg",
    "postgresql+psycopg2",
    "postgresql+asyncpg",
}


def _normalize_database_url(raw_url: str) -> URL:
    """Parse a Postgres URL, enforce asyncpg driver, and strip libpq sslmode."""
    url = make_url(raw_url)
    if url.drivername not in _POSTGRES_SCHEMES:
        raise ValueError("Unsupported database scheme; expected PostgreSQL.")
    if url.drivername != "postgresql+asyncpg":
        url = url.set(drivername="postgresql+asyncpg")

    if "sslmode" in url.query:
        query = dict(url.query)
        query.pop("sslmode", None)
        url = url.set(query=query)

    return url


def create_postgres_engine(
    database_url: SecretStr | None,
    *,
    timeout_seconds: float = 10.0,
) -> AsyncEngine | None:
    """Build an asyncpg SQLAlchemy engine with SSL required, or None if unconfigured."""
    raw_url = database_url.get_secret_value().strip() if database_url else ""
    if not raw_url:
        return None

    url = _normalize_database_url(raw_url)
    return create_async_engine(
        url,
        pool_pre_ping=True,
        connect_args={
            "ssl": "require",
            "timeout": timeout_seconds,
            "command_timeout": timeout_seconds,
        },
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create an async session maker bound to the given engine."""
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


def init_postgres(app: FastAPI, settings: Settings) -> None:
    """Initialize Postgres engine and session factory on app.state."""
    app.state.db_engine = None
    app.state.db_session_factory = None
    try:
        engine = create_postgres_engine(
            settings.database_url,
            timeout_seconds=settings.db_ping_timeout_seconds,
        )
    except Exception as exc:
        # Never log raw DATABASE_URL or driver exception text that could include secrets.
        logger.warning("Failed to configure database engine (%s)", type(exc).__name__)
        return

    if engine is None:
        return

    app.state.db_engine = engine
    app.state.db_session_factory = create_session_factory(engine)


async def close_postgres(app: FastAPI) -> None:
    """Dispose the Postgres engine on application shutdown."""
    engine: AsyncEngine | None = getattr(app.state, "db_engine", None)
    app.state.db_engine = None
    app.state.db_session_factory = None
    if engine is not None:
        await engine.dispose()


async def check_postgres_ready(
    engine: AsyncEngine | None,
    *,
    timeout_seconds: float = 10.0,
) -> None:
    """Run SELECT 1 with a short timeout; raise 503 AppError if unavailable."""
    if engine is None:
        raise AppError(
            code="DATABASE_UNAVAILABLE",
            message="Database is unavailable.",
            status_code=503,
        )

    async def _ping() -> None:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    try:
        await asyncio.wait_for(_ping(), timeout=timeout_seconds)
    except (TimeoutError, SQLAlchemyError, OSError) as exc:
        logger.warning("Database readiness check failed (%s)", type(exc).__name__)
        raise AppError(
            code="DATABASE_UNAVAILABLE",
            message="Database is unavailable.",
            status_code=503,
        ) from exc


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield an AsyncSession for the current request, or raise 503 if unconfigured."""
    session_factory: async_sessionmaker[AsyncSession] | None = getattr(
        request.app.state, "db_session_factory", None
    )
    if session_factory is None:
        raise AppError(
            code="DATABASE_UNAVAILABLE",
            message="Database is unavailable.",
            status_code=503,
        )

    async with session_factory() as session:
        yield session


DbSessionDep = Annotated[AsyncSession, Depends(get_db_session)]
