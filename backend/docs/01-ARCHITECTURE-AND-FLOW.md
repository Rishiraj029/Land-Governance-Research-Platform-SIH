# 01 · Architecture and Request Flow

Status words used in all docs: **Exists** (seen in your GitHub code), **Scaffold** (on your computer, as you described it), **Planned** (not built), **Unverified** (cannot be confirmed from the code).

## 1. The big picture

### Today (Exists)
```mermaid
flowchart LR
  R[React app] -->|almost all data| S[(Supabase: Auth, Postgres, Storage)]
  R -->|AI search only| E[Express server]
  E --> S
  E --> G[Gemini]
```
The browser talks to the database directly. The only protection there is Supabase **Row Level Security (RLS)**: rules inside the database that decide which rows each user may see.

### Target (Planned)
```mermaid
flowchart LR
  R[React app] -->|login| A[Supabase Auth]
  R -->|all data, with token| F[FastAPI]
  F --> P[(Postgres + PostGIS + pgvector)]
  F --> X[(Redis)]
  F --> N[(Neo4j)]
  F --> O[(Supabase Storage)]
  F --> G[Gemini]
```
You move one feature at a time. Until a feature moves, it keeps using Supabase directly, so **do not remove RLS rules**.

## 2. The four layers

Think of a government office.

| Layer | Office role | Job |
|---|---|---|
| Router | Front desk | Takes the form, checks it is filled correctly, hands back the reply |
| Auth/RBAC | Security guard | Checks who you are and what your role allows |
| Service | Officer | Applies the rules and makes the decision |
| Repository | Record keeper | Fetches and stores records, asks no questions |

**Why bother?**
- You can change the database without touching HTTP code.
- You can test business rules without running a server.
- Permission rules live in one place, so you cannot forget them in one endpoint.
- In an interview you can point to each responsibility.

**The dependency rule:** calls go downward only. A repository never imports a service. A service never imports a router.

## 3. One request, step by step
`GET /api/v1/repository/documents/{id}` (Planned)

```mermaid
sequenceDiagram
  participant B as Browser
  participant R as Router
  participant A as Auth
  participant S as Service
  participant D as Repository
  participant P as Postgres
  B->>R: GET document + token
  R->>A: who is this?
  A->>A: verify token signature and expiry
  A->>P: read role from profiles
  A-->>R: user id + role
  R->>S: get_document(id, user)
  S->>S: role -> allowed tiers
  S->>D: find(id, tiers, user id)
  D->>P: SELECT ... WHERE id AND (tier allowed OR owner)
  P-->>D: row or nothing
  D-->>S: document or None
  S-->>R: document, or NotFound
  R-->>B: 200, or 404
```
A forbidden document returns **404, not 403**, so nobody can learn that it exists.

## 4. Who stores what

| Store | Holds | Analogy | If it is lost |
|---|---|---|---|
| PostgreSQL | All real data | The official register | Serious. This is the source of truth |
| PostGIS (inside Postgres) | Map points and shapes | The register's maps | Same as above |
| pgvector (inside Postgres) | Meaning-numbers for text chunks | The register's index by meaning | Rebuild from the files |
| Redis | Cache, request counters, job status | Sticky notes | App is slower, running job status is lost |
| Neo4j | Links: what cites, covers, comes from what | A wall of connected pins | Rebuild from Postgres |

**Rule:** write to Postgres first. Redis and Neo4j are copies or helpers, never the only home of anything important.

PostGIS and pgvector are **extensions**, not separate servers. `db/postgres.py` is their only connection module.

## 5. Why not fewer databases?
Postgres alone can do most of this project. Redis and Neo4j each add something to run and keep in sync, so add them only when their phase arrives:
- **Redis** when AI calls need rate limits and caching (Phase 4).
- **Neo4j** when you have real relationship data to walk several steps through (Phase 6). Be ready to say in interviews why a join table was not enough.

## 6. An honest limit
`README.md` describes a self-hosted, sovereign target (own AI models, Keycloak, Indian government cloud). This build uses hosted Supabase and Gemini for speed. Say so plainly: it is an MVP trade-off, and keeping AI calls behind one service file lets you swap the provider later.
