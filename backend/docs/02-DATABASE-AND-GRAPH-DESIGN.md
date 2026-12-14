# 02 · Database and Graph Design

## 1. How much is verified
The repo has seed data and access rules but **no `CREATE TABLE` script**. Table and column names below come from your frontend code and SQL files. **Column types, foreign keys, indexes and defaults are Unverified.**

**Do this first (Phase 2):** run these in the Supabase SQL Editor, save the output as `supabase/current_schema.txt`, and check this doc against it.
```sql
select table_name, column_name, data_type, is_nullable, column_default
from information_schema.columns
where table_schema = 'public'
order by table_name, ordinal_position;

select tablename, policyname, cmd, roles, qual, with_check
from pg_policies where schemaname = 'public' order by tablename;

select relname, relrowsecurity from pg_class
where relnamespace = 'public'::regnamespace and relkind = 'r';
```

## 2. Existing tables
| Table | Columns seen in code |
|---|---|
| `profiles` | id (= auth user id), full_name, role, institution, created_at, updated_at |
| `repository_documents` | id, title, description, summary, content_type, theme, author, institution, state, district, language, access_tier, file_path, file_name, file_size, mime_type, published_at, created_by (can be null), created_at, updated_at |
| `document_bookmarks` | id, user_id, document_id, created_at |
| `saved_searches` | id, user_id, name, query, filters, created_at |
| `gis_features` | id, name, state, district, category, theme, **latitude, longitude**, description, dataset_name, created_at |
| `dashboard_indicators` | id, indicator_name, category, state, district, year, value, unit, source, description, created_at |
| `simulation_runs` | id, user_id, scenario_name, parameters, results, created_at |
| `innovations` | id, title, description, category, state, district, status, submitted_by, organization, support_count, created_at, updated_at |
| `innovation_support` | id, user_id, innovation_id, created_at |
| `workspaces` | id, name, description, owner_id, status, created_at, updated_at |
| `workspace_members` | id, workspace_id, user_id, role, created_at |
| `workspace_documents` | id, workspace_id, document_id, added_by |
| `research_notes` | id, workspace_id, user_id, title, content, created_at, updated_at |
| `workspace_tasks` | id, workspace_id, assigned_to, title, description, status, due_date, created_by, created_at, updated_at |
| `workspace_activity` | id, workspace_id, user_id, action, details, created_at |

Workspaces are **real tables**, not mock data. Only some dropdown lists still come from `mockWorkspaceData.ts`. Policy proposal drafts are the part kept in browser `localStorage`.

```mermaid
erDiagram
  profiles ||--o{ repository_documents : uploads
  profiles ||--o{ workspaces : owns
  profiles ||--o{ simulation_runs : saves
  workspaces ||--o{ workspace_members : has
  workspaces ||--o{ workspace_documents : collects
  workspaces ||--o{ research_notes : has
  workspaces ||--o{ workspace_tasks : has
  repository_documents ||--o{ workspace_documents : "added to"
  repository_documents ||--o{ document_bookmarks : saved
  repository_documents ||--o{ document_chunks : "split into (planned)"
  innovations ||--o{ innovation_support : receives
```

## 3. PostGIS (Planned)
Map data is currently two plain number columns. Keep them and add a point column that fills itself, so the frontend keeps working.
```sql
create extension if not exists postgis with schema extensions;

alter table public.gis_features
  add column geom geography(Point, 4326)
  generated always as (
    st_setsrid(st_makepoint(longitude::double precision,
                            latitude::double precision), 4326)::geography
  ) stored;

create index on public.gis_features using gist (geom);
```
Note the order: **longitude first, then latitude**. This enables "everything within 50 km of this point" with `ST_DWithin`.

## 4. Chunk table for RAG (Planned)
A **chunk** is a short piece of a document. An **embedding** is a list of numbers that captures its meaning.
```sql
create extension if not exists vector with schema extensions;

create table public.document_chunks (
  id              uuid primary key default gen_random_uuid(),
  document_id     uuid not null references public.repository_documents(id) on delete cascade,
  chunk_index     int  not null,
  page_number     int  not null,
  content         text not null,
  embedding       vector(768) not null,
  embedding_model text not null,
  content_tsv     tsvector generated always as (to_tsvector('english', content)) stored,
  created_at      timestamptz not null default now(),
  unique (document_id, chunk_index)
);

create index on public.document_chunks using gin (content_tsv);

-- the browser must never read chunks directly
alter table public.document_chunks enable row level security;
revoke all on public.document_chunks from anon, authenticated;
```
- The access tier is **not copied** here. Queries join to `repository_documents`, so changing a tier takes effect at once.
- No vector index yet. With a few thousand chunks, an exact scan is fast and never misses a result. Add an HNSW index when search gets slow, and then test filtered searches again.

## 5. Changes to schema
Put each change in a new, numbered file such as `supabase/migrations/002_document_chunks.sql`. Never edit a script you already ran.

## 6. Redis keys (Planned)
Pattern: `lgp:<environment>:<purpose>:<details>`. Every key gets an expiry time (TTL).

| Key | Holds | TTL |
|---|---|---|
| `lgp:dev:cache:indicators:<filter-hash>` | Dashboard results | 10 min |
| `lgp:dev:cache:docs:public:<query-hash>` | Lists for signed-out visitors only | 5 min |
| `lgp:dev:rate:ai:<user-id or ip>:<minute>` | AI request count | 60 s |
| `lgp:dev:job:ingest:<job-id>` | queued / running / done / failed | 24 h |

**Cache-aside:** look in Redis, if missing query Postgres, then store the result.
**Danger:** a cache key that ignores the user can show one person's restricted results to another. Cache only public results at first.

## 7. Neo4j graph (Planned, Phase 6)
| Node | Key | Filled from |
|---|---|---|
| `Document` | id, access_tier | `repository_documents` (exists) |
| `Theme` | name | `theme` column (exists) |
| `Institution` | name | `institution` column (exists) |
| `District`, `State` | name + state | `district`, `state` columns (exists) |
| `Policy`, `Dataset` | id | **No data source yet** |

| Relationship | Data available now? |
|---|---|
| `(Document)-[:ABOUT]->(Theme)` | Yes |
| `(Document)-[:PUBLISHED_BY]->(Institution)` | Yes |
| `(Document)-[:COVERS]->(District)-[:IN_STATE]->(State)` | Partly. Some rows say "India / National" |
| `(Document)-[:CITES]->(Document)` | **No.** Needs citation extraction or manual entry |
| `(Policy)-[:TARGETS_REGION]->(District)` | **No** |
| `(Dataset)-[:DERIVED_FROM]->(Dataset)` | **No** |

Build the first three by a sync script that can be re-run safely (`MERGE`). Graph queries must filter by `access_tier` too.

## 8. Data quality warning
- GIS and dashboard seed data is **illustrative**. Do not present it as real statistics.
- `supabase/REPOSITORY_DATA_AUDIT.md` marks only 8 of 18 audited documents as verified. Do not let AI answers cite the unverified ones as real publications.
