# 05 · API Design and Conventions

Everything here is **Planned**. Only `/api/health` and `/api/ai/search` exist today, on Express.

## 1. Rules
- Base path `/api/v1`. Nouns, plural, lowercase: `/repository/documents`.
- JSON fields in `snake_case`. The frontend maps them to camelCase, as it already does.
- IDs are UUIDs. Times are ISO 8601 in UTC.
- Never take `user_id` or `role` from the request. Take them from the token.
- Every route has Pydantic input and output models.

## 2. Response shapes
Success:
```json
{ "data": { "id": "..." }, "meta": { "request_id": "..." } }
```
List:
```json
{ "data": [], "meta": { "page": 1, "page_size": 20, "total": 87, "request_id": "..." } }
```
Error:
```json
{
  "error": { "code": "DOCUMENT_NOT_FOUND", "message": "Document not found.", "details": null },
  "meta": { "request_id": "..." }
}
```
Pagination: `?page=1&page_size=20`, maximum 100, always with a stable sort order.

## 3. Errors
Services raise app errors. One handler in `main.py` turns them into responses, so services stay free of HTTP.

| Status | When |
|---|---|
| 200 / 201 / 202 / 204 | OK / created / accepted for background work / deleted |
| 401 | No token where needed, or a bad token |
| 403 | Signed in, role not allowed to do this action |
| 404 | Missing, **or you may not see it** |
| 409 | Duplicate (already supported, already bookmarked) |
| 422 | Invalid input |
| 429 | Too many requests |
| 500 / 503 | Our bug / a service we depend on is down |

Never send stack traces or database messages to the client.

## 4. Endpoint map
"Any" = no login. "User" = any signed-in account. Lists are filtered by tier automatically.

### Health and account
| Method and path | Who | Phase |
|---|---|---|
| `GET /health` (app is alive) | Any | 2 |
| `GET /health/ready` (database reachable) | Any | 2 |
| `GET, PATCH /me` | User | 2 |
| `GET /admin/users`, `PATCH /admin/users/{id}/role` | admin | 6 |

### Repository
| Method and path | Who | Phase |
|---|---|---|
| `GET /repository/documents` (search, filters, sort) | Any | 2 |
| `GET /repository/documents/{id}` | Any | 2 |
| `GET /repository/documents/{id}/download-url` | Any, tier checked | 2 |
| `GET /repository/filters` | Any | 2 |
| `POST /repository/documents` (upload) | User | 3 |
| `POST /repository/documents/{id}/ingest` | Owner or admin | 3 |
| `GET /jobs/{job_id}` | Job owner | 4 |

### AI / RAG
| Method and path | Who | Phase |
|---|---|---|
| `POST /ai/search` (ranked passages) | Any | 4 |
| `POST /ai/ask` (answer with citations) | Any | 4 |

### GIS, dashboards, simulations
| Method and path | Who | Phase |
|---|---|---|
| `GET /gis/features` (state, category, `bbox`, or `near`) | Any | 5 |
| `GET /dashboards/indicators`, `GET /dashboards/filters` | Any | 5 |
| `GET /simulations/scenarios` | Any | 5 |
| `POST /simulations/runs` (server calculates and saves) | User | 5 |
| `GET /simulations/runs` | Own only | 5 |

### Workspaces, innovation, personal, graph
| Method and path | Who | Phase |
|---|---|---|
| `GET, POST /workspaces` | User | 6 |
| `GET, PATCH, DELETE /workspaces/{id}` | Member / owner | 6 |
| `.../workspaces/{id}/members`, `documents`, `notes`, `tasks`, `activity` | Member / owner | 6 |
| `GET /innovations` | Any | 6 |
| `POST /innovations` | User | 6 |
| `PUT, DELETE /innovations/{id}/support` | User | 6 |
| `GET, POST, DELETE /me/saved-searches`, `/me/bookmarks` | Own only | 6 |
| `GET /graph/documents/{id}/related` | Any | 6 |

## 5. Example
`POST /api/v1/ai/ask`
```json
{ "question": "How do digitised land records affect tenure security?" }
```
```json
{
  "data": {
    "answer": "Accessible digital records can support clearer documentation [1].",
    "citations": [ { "number": 1, "document_id": "...", "title": "...", "page": 4 } ],
    "disclaimer": "AI-generated. Not official government advice."
  },
  "meta": { "request_id": "..." }
}
```

## 6. Moving the frontend
FastAPI runs on port 8000, Express on 4000. In `frontend/vite.config.ts`, list the new rule **before** the old one:
```ts
proxy: {
  '^/api/v1/': { target: 'http://localhost:8000', changeOrigin: true },
  '^/api/':    { target: 'http://localhost:4000', changeOrigin: true },
}
```
Move one `lib/supabase*.ts` file at a time. `pages/ApiPortal.tsx` also lists the old paths, so update it when Express is removed.
