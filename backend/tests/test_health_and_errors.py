from uuid import UUID

import httpx

from app.core.config import Settings
from app.core.exceptions import AppError
from app.main import create_app


def _make_client(*, mcp_enabled: bool = False) -> httpx.AsyncClient:
    app = create_app(Settings(mcp_enabled=mcp_enabled))

    @app.get("/_test/app-error")
    async def trigger_app_error() -> None:
        raise AppError(
            code="DOCUMENT_NOT_FOUND",
            message="Document not found.",
            status_code=404,
            details={"id": "123"},
        )

    @app.get("/_test/validation/{item_id}")
    async def trigger_validation_error(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    @app.get("/_test/crash")
    async def trigger_crash() -> None:
        raise RuntimeError("secret database password leaked")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def test_root_returns_welcome_message() -> None:
    async with _make_client() as client:
        response = await client.get("/")

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == {"message": "Welcome to the home page"}
    request_id = body["meta"]["request_id"]
    UUID(request_id)
    assert response.headers["X-Request-ID"] == request_id


async def test_health_returns_ok_and_request_id() -> None:
    async with _make_client() as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == {"status": "ok"}
    request_id = body["meta"]["request_id"]
    UUID(request_id)
    assert response.headers["X-Request-ID"] == request_id


async def test_every_request_gets_a_unique_request_id() -> None:
    async with _make_client() as client:
        first = await client.get("/api/v1/health")
        second = await client.get("/api/v1/health")

    first_id = first.json()["meta"]["request_id"]
    second_id = second.json()["meta"]["request_id"]
    assert first_id != second_id
    assert first.headers["X-Request-ID"] == first_id
    assert second.headers["X-Request-ID"] == second_id


async def test_app_error_uses_standard_error_format() -> None:
    async with _make_client() as client:
        response = await client.get("/_test/app-error")

    assert response.status_code == 404
    body = response.json()
    assert body["error"] == {
        "code": "DOCUMENT_NOT_FOUND",
        "message": "Document not found.",
        "details": {"id": "123"},
    }
    request_id = body["meta"]["request_id"]
    UUID(request_id)
    assert response.headers["X-Request-ID"] == request_id


async def test_validation_error_uses_standard_error_format() -> None:
    async with _make_client() as client:
        response = await client.get("/_test/validation/not-an-int")

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["message"] == "Request validation failed."
    assert isinstance(body["error"]["details"], list)
    assert body["error"]["details"][0]["loc"] == ["path", "item_id"]
    request_id = body["meta"]["request_id"]
    UUID(request_id)
    assert response.headers["X-Request-ID"] == request_id


async def test_unknown_route_uses_standard_error_format() -> None:
    async with _make_client() as client:
        response = await client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error"] == {
        "code": "NOT_FOUND",
        "message": "Not Found",
        "details": None,
    }
    request_id = body["meta"]["request_id"]
    UUID(request_id)
    assert response.headers["X-Request-ID"] == request_id


async def test_unhandled_crash_hides_stack_trace_and_internal_message() -> None:
    async with _make_client() as client:
        response = await client.get("/_test/crash")

    assert response.status_code == 500
    body = response.json()
    assert body["error"] == {
        "code": "INTERNAL_ERROR",
        "message": "An unexpected error occurred.",
        "details": None,
    }
    assert "secret database password leaked" not in response.text
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text
    request_id = body["meta"]["request_id"]
    UUID(request_id)
    assert response.headers["X-Request-ID"] == request_id


async def test_mcp_disabled_by_default() -> None:
    assert Settings().mcp_enabled is False
    app = create_app(Settings())
    route_paths = {getattr(route, "path", None) for route in app.routes}
    assert "/mcp" not in route_paths

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/mcp")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_mcp_mounted_only_when_enabled() -> None:
    app = create_app(Settings(mcp_enabled=True))
    route_paths = {getattr(route, "path", None) for route in app.routes}
    assert "/mcp" in route_paths
