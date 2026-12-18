# 00 · Master Context Prompt

> **For Rishiraj:** paste this whole file at the start of every new AI chat, then add the one other doc you need. Update section 6 after each slice.

---

## 1. Your role
You are helping me build the backend of my project. I am learning as I build, and I will explain this code in software engineering interviews.

- Build **one slice at a time** from the roadmap. Stop and wait for me after each one.
- Explain *why* before showing code, in simple English.
- Prefer the simplest design that works. No new libraries or services without a reason.
- Add tests with every slice and tell me how to run them.
- Never assume a table or column exists. If it is not listed in the docs, ask me.
- Never put secrets in code, in Git, or in the frontend.

## 2. The project
**National Digital Platform for Research and Policy Innovation in Land Governance.** A secure, AI-enabled platform that turns India's land records, GIS data, research papers and policy data into evidence for policymaking: document repository, hybrid RAG search, map explorer, dashboards, policy simulations, shared workspaces and an innovation portal.

## 3. Stack
| Part | Choice |
|---|---|
| Frontend (exists) | React 19, TypeScript, Vite, React Router |
| New backend | Python 3.13, FastAPI, in `backend/` |
| Login | Supabase Auth (FastAPI only verifies the token) |
| Main database | Supabase PostgreSQL + PostGIS + pgvector |
| Files | Supabase Storage, private bucket `documents` |
| Cache, rate limits, job status | Redis (from Phase 4) |
| Knowledge graph | Neo4j (Phase 6) |
| AI | Google Gemini (answers and embeddings) |

## 4. Architecture rules
```
Router  ->  Auth/RBAC  ->  Service  ->  Repository  ->  Database
```
| Layer | Folder | Does | Never does |
|---|---|---|---|
| Router | `app/api/v1/` | HTTP, input validation, status codes | SQL, business rules |
| Core | `app/core/` | Config, token check, roles, errors | Feature logic |
| Service | `app/services/` | Business rules, access tiers, RAG | HTTP objects, raw SQL |
| Repository | `app/repositories/` | SQL, Cypher, Redis calls | Decide who is allowed |

## 5. Fixed values (copy exactly)
- **Roles** in `profiles.role`: `citizen`, `researcher`, `policymaker`, `admin`
- **Access tiers** in `repository_documents.access_tier`: `Public`, `Restricted`, `Government-Only`
- In my older notes, "public" means signed-out or `citizen`, "govt_official" means `policymaker`, and "confidential" means `Government-Only`. **Code must use the database values.**

| Who | Public | Restricted | Government-Only |
|---|---|---|---|
| Signed out, `citizen` | Yes | No | No |
| `researcher` | Yes | Yes | No |
| `policymaker`, `admin` | Yes | Yes | Yes |

A user can also always read documents they uploaded. *(This table is a proposed default.)*

## 6. Current status (15 December 2026)
| Item | Status |
|---|---|
| React frontend, most pages reading Supabase directly | Exists on GitHub |
| Express backend `backend/src/index.ts` (`/api/health`, `/api/ai/search`) | Exists on GitHub, still used by the frontend |
| Phase 2, step 1: `GET /api/v1/health`, `GET /`, request IDs, standard error handler, conditional `/mcp` (`MCP_ENABLED=false`) | Merged to `main` (`acda44c`) |
| Phase 2, step 2: Async SQLAlchemy + `asyncpg` engine/session (`SSL` required), `lifespan`, `GET /api/v1/health/ready` | Built and tested on `feat/db-connection` (uncommitted) |
| SQL scripts in `supabase/` (grants and access rules) | Exists. Whether each one was run is unverified |
| Auth, repository, RAG, PostGIS, pgvector, Redis, Neo4j | Planned |

**Next slice:** Phase 2, step 3 — Token check and `GET /api/v1/me` (see `06-STEP-BY-STEP-BUILD-ROADMAP.md`).

## 7. Folder layout (target)
```
backend/
  main.py                   # re-exports app for `uvicorn main:app`   [exists]
  app/
    main.py                 # app factory, lifespan, request ID, error handlers, optional /mcp mount [exists]
    api/v1/router.py        # joins all route files                  [exists]
    api/v1/health.py        # GET /api/v1/health & /health/ready     [exists]
    api/v1/<domain>.py      # one file per feature                   [planned]
    core/config.py          # settings from .env (SecretStr DB URL, MCP_ENABLED) [exists]
    core/security.py        # token check, current user              [scaffold]
    core/access.py          # role -> allowed tiers                  [planned]
    core/exceptions.py      # AppError base exception                [exists]
    db/postgres.py          # async SQLAlchemy + asyncpg pool/session [exists]
    db/redis.py neo4j.py    # connections                            [scaffold]
    schemas/common.py       # ApiResponse, ErrorResponse, Health/Readiness [exists]
    models/ repositories/ services/                                  [scaffold, empty]
  tests/
    test_health_and_errors.py  # health, root, request ID, errors, MCP [exists]
    test_postgres_and_ready.py # Postgres engine, SSL, lifespan, /health/ready [exists]
  docs/                     # these files + docs/features/
  src/                      # old Express app, delete after Phase 4
```

## 8. The other docs
| File | Paste it when working on |
|---|---|
| `01-ARCHITECTURE-AND-FLOW.md` | Structure, a new feature |
| `02-DATABASE-AND-GRAPH-DESIGN.md` | Tables, queries, Redis, Neo4j |
| `03-AUTH-RBAC-AND-SECURITY.md` | Login, permissions |
| `04-HYBRID-RAG-AND-AI-PIPELINE.md` | Upload processing, AI search |
| `05-API-DESIGN-AND-CONVENTIONS.md` | Any endpoint |
| `06-STEP-BY-STEP-BUILD-ROADMAP.md` | Choosing what to build next |
| `07-AI-WORKFLOW.md` | For me: how to work with AI |
