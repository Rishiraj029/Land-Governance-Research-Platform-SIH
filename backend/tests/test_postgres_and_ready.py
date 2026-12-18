import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request

from app.core.config import Settings
from app.core.exceptions import AppError
from app.db import postgres
from app.main import create_app


class _FakeConnection:
    def __init__(
        self,
        *,
        error: Exception | None = None,
        delay: float = 0.0,
    ) -> None:
        self.error = error
        self.delay = delay
        self.executed_sql: list[str] = []

    async def execute(self, statement: Any) -> None:
        if self.delay > 0:
            await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        self.executed_sql.append(str(statement))


class _FakeEngine:
    def __init__(self, connection: _FakeConnection) -> None:
        self.connection = connection
        self.disposed = False

    @asynccontextmanager
    async def connect(self):
        yield self.connection

    async def dispose(self) -> None:
        self.disposed = True


async def test_health_liveness_works_without_database() -> None:
    app = create_app(Settings(_env_file=None, database_url=None))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["data"] == {"status": "ok"}


async def test_health_ready_returns_503_when_database_not_configured() -> None:
    app = create_app(Settings(_env_file=None, database_url=None))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["error"] == {
        "code": "DATABASE_UNAVAILABLE",
        "message": "Database is unavailable.",
        "details": None,
    }
    request_id = body["meta"]["request_id"]
    UUID(request_id)
    assert response.headers["X-Request-ID"] == request_id


async def test_health_ready_returns_200_when_select_1_succeeds() -> None:
    app = create_app(Settings(_env_file=None, database_url=None))
    fake_connection = _FakeConnection()
    app.state.db_engine = _FakeEngine(fake_connection)

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == {"status": "ready", "database": "ok"}
    UUID(body["meta"]["request_id"])
    assert fake_connection.executed_sql == ["SELECT 1"]


async def test_health_ready_returns_503_on_db_error_without_leaking_url(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_dsn = "postgresql+asyncpg://postgres:super_secret_pw@db.internal.test:5432/app"
    app = create_app(Settings(_env_file=None, database_url=None))
    app.state.db_engine = _FakeEngine(
        _FakeConnection(error=SQLAlchemyError(f"connection failed for {secret_dsn}"))
    )

    caplog.set_level(logging.WARNING)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "super_secret_pw" not in response.text
    assert "db.internal.test" not in response.text
    assert "super_secret_pw" not in caplog.text
    assert "db.internal.test" not in caplog.text


def test_default_db_ping_timeout_allows_remote_pooler() -> None:
    settings = Settings(_env_file=None)
    assert settings.db_ping_timeout_seconds == 10.0


async def test_health_ready_returns_503_on_timeout() -> None:
    app = create_app(
        Settings(_env_file=None, database_url=None, db_ping_timeout_seconds=0.05)
    )
    app.state.db_engine = _FakeEngine(_FakeConnection(delay=0.5))

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


async def test_lifespan_opens_and_disposes_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_engine = _FakeEngine(_FakeConnection())
    fake_engine.dispose = AsyncMock(wraps=fake_engine.dispose)  # type: ignore[method-assign]
    monkeypatch.setattr(postgres, "create_postgres_engine", lambda *a, **kw: fake_engine)
    monkeypatch.setattr(postgres, "create_session_factory", lambda engine: "fake-factory")

    settings = Settings(
        _env_file=None,
        database_url=SecretStr("postgresql://postgres:secret_pw@localhost:5432/app"),
    )
    assert "secret_pw" not in repr(settings)

    app = create_app(settings)
    async with app.router.lifespan_context(app):
        assert app.state.db_engine is fake_engine
        assert app.state.db_session_factory == "fake-factory"

    fake_engine.dispose.assert_awaited_once()
    assert app.state.db_engine is None
    assert app.state.db_session_factory is None


def test_create_postgres_engine_requires_ssl_and_strips_sslmode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_create_async_engine(url: Any, **kwargs: Any) -> str:
        captured["url"] = url
        captured["kwargs"] = kwargs
        return "fake-engine"

    monkeypatch.setattr(postgres, "create_async_engine", fake_create_async_engine)

    engine = postgres.create_postgres_engine(
        SecretStr("postgres://user:secret_pw@db.supabase.co:5432/postgres?sslmode=require"),
        timeout_seconds=2.5,
    )

    assert engine == "fake-engine"
    assert captured["url"].drivername == "postgresql+asyncpg"
    assert "sslmode" not in captured["url"].query
    assert captured["kwargs"]["pool_pre_ping"] is True
    assert captured["kwargs"]["connect_args"] == {
        "ssl": "require",
        "timeout": 2.5,
        "command_timeout": 2.5,
    }


async def test_get_db_session_yields_session_and_raises_503_when_unconfigured() -> None:
    app = create_app(Settings(_env_file=None, database_url=None))
    request = Request({"type": "http", "app": app, "headers": []})

    with pytest.raises(AppError) as exc_info:
        async for _ in postgres.get_db_session(request):
            pass
    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "DATABASE_UNAVAILABLE"

    closed = False
    fake_session = object()

    class _FakeSessionFactory:
        def __call__(self):
            return self

        async def __aenter__(self):
            return fake_session

        async def __aexit__(self, exc_type, exc, tb):
            nonlocal closed
            closed = True

    app.state.db_session_factory = _FakeSessionFactory()
    yielded: list[Any] = []
    async for session in postgres.get_db_session(request):
        yielded.append(session)

    assert yielded == [fake_session]
    assert closed is True
