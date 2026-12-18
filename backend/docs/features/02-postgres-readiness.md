# Feature 02: PostgreSQL Connection & Readiness Check (Phase 2, Step 2)

## 1. What it does, and why we need it
- Connects FastAPI to PostgreSQL using an **async engine** (a shared pool of reusable database connections) and **async session** (one unit of database work per request).
- Opens the engine when the app starts and closes it cleanly when the app shuts down using FastAPI **lifespan**.
- Adds `GET /api/v1/health/ready`, which runs `SELECT 1` with a short timeout to verify the database is reachable, while keeping `GET /api/v1/health` working without any database.

## 2. Endpoints
- `GET /api/v1/health/ready`
  - **Example request:** `GET /api/v1/health/ready`
  - **Success (`200`):**
    ```json
    { "data": { "status": "ready", "database": "ok" }, "meta": { "request_id": "..." } }
    ```
  - **Error (`503`, database missing, down, or timed out):**
    ```json
    {
      "error": { "code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable.", "details": null },
      "meta": { "request_id": "..." }
    }
    ```

## 3. Files added or changed
- `backend/app/core/config.py`: Changed `database_url` default to `None` (`SecretStr`) so an unconfigured database is detected, and added `db_ping_timeout_seconds` (`10.0`).
- `backend/app/db/postgres.py`: Added URL normalization (`postgresql+asyncpg`), SSL requirement (`ssl="require"`), engine/session factory helpers, `check_postgres_ready()`, and `get_db_session` (`DbSessionDep`).
- `backend/app/schemas/common.py`: Added `ReadinessStatus` (`status: "ready"`, `database: "ok"`).
- `backend/app/api/v1/health.py`: Added `GET /health/ready` calling `check_postgres_ready()` (keeps SQL out of the router).
- `backend/app/main.py`: Added `lifespan` in `create_app()` to initialize and dispose the Postgres engine on startup/shutdown.
- `backend/.env.example`: Documented `DB_PING_TIMEOUT_SECONDS` and the Supabase session pooler note.
- `backend/tests/test_postgres_and_ready.py`: 9 tests covering `/health`, `/health/ready` (`200`, `503` unconfigured, `503` error, `503` timeout), the 10 second default timeout, lifespan, SSL, and `get_db_session` without a real database.

## 4. How a request flows step by step
1. On app startup, `lifespan` in `main.py` calls `init_postgres()`, which stores `db_engine` and `db_session_factory` on `app.state` (if `DATABASE_URL` is configured).
2. `GET /api/v1/health/ready` enters `get_health_ready()` in `app/api/v1/health.py`.
3. It calls `check_postgres_ready(engine, timeout_seconds=...)` in `app/db/postgres.py`.
4. `check_postgres_ready` runs `SELECT 1` inside `asyncio.wait_for(...)`.
5. If it succeeds, the route returns `200` `ApiResponse[ReadinessStatus]`. If `engine` is `None`, times out, or raises a DB/network error, it raises `AppError(..., status_code=503)`, and `main.py` returns the standard `503` JSON error.

## 5. Decisions made
- **Store engine on `app.state` instead of global module variables:** Makes each `create_app(settings)` call isolated for testing.
- **Require SSL via `connect_args={"ssl": "require"}` and strip `sslmode`:** `asyncpg` crashes if `?sslmode=require` stays in the URL query string, so stripping it and setting `ssl="require"` works cleanly with Supabase URLs.
- **Ping timeout is 10 seconds, not 3:** The Supabase pooler is in another region. Opening the SSL connection can take longer than 3 seconds, so a 3 second limit looked like the database was down even when it was fine. 10 seconds gives that handshake room and still fails fast if the database is really unreachable.

## 6. New settings, packages, and database changes
- **Settings (`.env` names only):** `DATABASE_URL` (already existed, now defaults to `None`), `DB_PING_TIMEOUT_SECONDS` (default `10.0`).
- **Packages:** None added (`sqlalchemy[asyncio]` and `asyncpg` were already in `requirements.txt`).
- **Database changes:** None (no tables or migrations).

## 7. How to test it
Run from `backend/`:
- `.\env\Scripts\python.exe -m pytest -v` -> **18 passed, 1 warning in 19.63s**
- `.\env\Scripts\ruff.exe check app tests` -> **All checks passed!**

## 8. Common errors and fixes
- **`TypeError: unexpected keyword argument 'sslmode'`**: Caused by `?sslmode=require` in `DATABASE_URL`; `_normalize_database_url()` strips `sslmode` automatically.
- **`503 DATABASE_UNAVAILABLE`**: Either `DATABASE_URL` is missing/empty in `.env`, the database is unreachable, the ping timed out, or port `6543` vs `5432` / firewall is blocking it. If the database is actually up and this still happens, raise `DB_PING_TIMEOUT_SECONDS`. The default is already `10.0` because `3.0` was too short for the remote Supabase pooler.

## 9. Security notes, what is left, and known limits
- **Security:** `DATABASE_URL` uses `SecretStr`, SSL is required, and error logs record only the exception class name (never the DSN or password).
- **What is left:** Phase 2, Step 3 — Supabase JWT verification (`core/security.py`) and `GET /api/v1/me`.
- **Known limits:** Readiness uses `ssl="require"` (encrypted transport) rather than custom CA pinning; tests mock the engine instead of hitting a live Postgres instance.

## 10. Interview questions
1. **Why separate `/health` and `/health/ready`?**
   `/health` checks if the Python process is alive (never fails because of a slow DB); `/health/ready` checks if dependencies like Postgres are ready to serve traffic.
2. **Why use `lifespan` instead of creating a new engine per request?**
   Creating a connection pool once at startup and closing it at shutdown reuses TCP/TLS handshakes and prevents leaking open connections.
3. **Why put `SELECT 1` in `app/db/postgres.py` instead of the router?**
   Following our layer rule, routers only handle HTTP and validation—keeping SQL out of routers makes the code cleaner and easier to test.
