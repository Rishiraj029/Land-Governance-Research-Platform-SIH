# Feature: Health API & Response Foundation (Phase 2, Step 1)

## What it does
- Adds `GET /api/v1/health` so you can check if the FastAPI server is alive.
- Gives **every** HTTP request a unique `request_id` (a UUID) in both the JSON response (`meta.request_id`) and the `X-Request-ID` header.
- Makes **all** errors (app errors, bad inputs, unknown routes, and unexpected crashes) return one consistent JSON shape, without ever leaking stack traces.
- Adds an `MCP_ENABLED` setting (default `false`) so `/mcp` is only turned on when you explicitly enable it.

## Endpoints
| Method & Path | Purpose | Example Response |
|---|---|---|
| `GET /api/v1/health` | Liveness check (no database) | `{"data": {"status": "ok"}, "meta": {"request_id": "..."}}` |
| `/mcp` | MCP server (only if `MCP_ENABLED=true`) | Returns standard `404` JSON when `MCP_ENABLED=false` |

## Files changed (and what each file does)
- `backend/app/core/config.py`: Holds app settings from `.env`. Added `mcp_enabled: bool = False`.
- `backend/app/core/exceptions.py`: Defines `AppError`, a clean Python error class that services can raise without knowing anything about HTTP.
- `backend/app/schemas/common.py`: Defines the standard Pydantic response shapes (`ApiResponse`, `ErrorResponse`, `ErrorDetail`, `Meta`, `HealthStatus`).
- `backend/app/api/v1/health.py`: Defines the `GET /health` route and returns `ApiResponse[HealthStatus]`.
- `backend/app/api/v1/router.py`: Connects `health.py` to the `/api/v1` router.
- `backend/app/main.py`: Builds the app with `create_app()`, attaches a `request_id` to every request via middleware, catches all 4 error types in one place, and mounts `/mcp` only when `mcp_enabled` is `True`.
- `backend/.env.example`: Documents `MCP_ENABLED=false` (no secrets).
- `backend/tests/test_health_and_errors.py`: Tests health check, unique request IDs, all 4 error types, no stack-trace leaks, and `MCP_ENABLED` on/off.
- `backend/docs/`: Fixed shifted doc filenames so `00`–`07` match their titles, and updated sections 6 and 7 of `00-MASTER-CONTEXT-PROMPT.md`.

## How it works (step by step)
1. A request arrives. Middleware in `main.py` creates a UUID `request_id` and saves it on `request.state.request_id`.
2. If the route succeeds (like `GET /api/v1/health`), it returns `{"data": ..., "meta": {"request_id": "..."}}` and the middleware adds `X-Request-ID` to the response headers.
3. If anything fails (`AppError`, `422` validation error, `404` unknown route, or a `500` crash), the global handlers in `main.py` catch it and return:
   `{"error": {"code": "...", "message": "...", "details": ...}, "meta": {"request_id": "..."}}`.
   On a `500` crash, the real error is logged on the server only; the client gets `"An unexpected error occurred."`.

## How to test
Run from `backend/`:
- `.\env\Scripts\python.exe -m pytest -v`
- `.\env\Scripts\ruff.exe check app tests`

## What is left
- Phase 2, Step 2: Add the PostgreSQL connection in `app/db/postgres.py` and `GET /api/v1/health/ready`.
