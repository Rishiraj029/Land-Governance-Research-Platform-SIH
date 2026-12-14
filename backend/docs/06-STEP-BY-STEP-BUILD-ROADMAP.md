# 06 · Build Roadmap

A **vertical slice** is one feature built through every layer, tested, and connected. Finish one before starting the next.

Phase 1 (scaffold) is done on your computer.

```mermaid
flowchart LR
  P0[Phase 0 Tidy up] --> P2[2 Auth + Repository] --> P3[3 Upload + Ingestion] --> P4[4 AI search] --> P5[5 GIS, Dashboards, Simulations] --> P6[6 Workspaces, Innovation, Graph]
```

## Phase 0 · Tidy up (do this first)
- [ ] Add `env/` and `__pycache__/` to `.gitignore`
- [ ] Commit and push the Python scaffold to `backend/`
- [ ] Run the three queries in doc 02 and save the output
- [ ] Check the `repository_documents` rules (doc 03, section 2) and fix them if open

**Done when:** GitHub shows the scaffold, and a `citizen` account cannot read a `Government-Only` row.

## Phase 2 · Foundations and first slice
Build in this order:
1. Settings, app start, `GET /health`, error handler, response shape
2. Database connection, `GET /health/ready`
3. Token check, `GET /me`
4. `core/access.py` with tests
5. Repository list, detail, filters, download URL
6. Point `supabaseRepository.ts` read functions at the API

**Database connection:** use the Supabase **session pooler** string (port 5432). The direct connection needs IPv6 on the free plan, and the transaction pooler (port 6543) does not support prepared statements ([guide](https://supabase.com/docs/guides/database/connecting-to-postgres)).

**Done when:**
- [ ] `pytest` passes, covering every role against every tier
- [ ] Bad or expired token gives 401, forbidden document gives 404
- [ ] No SQL in routers
- [ ] The Repository page works through FastAPI
- [ ] You can explain the request flow without notes

## Phase 3 · Upload and ingestion
1. `document_chunks` migration (turns on pgvector)
2. Upload endpoint with tier, size and type checks
3. Extract, chunk, embed, save
4. Re-ingest endpoint

**Done when:**
- [ ] A real public PDF produces chunks with correct page numbers
- [ ] Ingesting twice creates no duplicates
- [ ] A failed Gemini call leaves no half-saved document chunks
- [ ] Non-public documents are not sent to a free Gemini key

## Phase 4 · AI search and Redis
1. Hybrid search (`/ai/search`)
2. Grounded answers (`/ai/ask`)
3. Redis: rate limit, job status, public cache
4. Switch the frontend, then delete the Express code and its proxy rule

**Done when:**
- [ ] Your test questions find the right pages
- [ ] A restricted passage never reaches a citizen
- [ ] Every answer has valid citations or says it cannot answer
- [ ] Too many requests gives 429
- [ ] With Redis off, normal reads still work (AI returns 503 to protect your quota)

## Phase 5 · GIS, dashboards, simulations
1. PostGIS column, GIS endpoints with `near` and `bbox`
2. Indicator endpoints with caching
3. Move the formulas from `frontend/src/lib/simulationEngine.ts` into a Python service

**Done when:**
- [ ] A distance query returns correct features
- [ ] Python and old TypeScript give the same results for all 4 scenarios
- [ ] The server, not the browser, calculates saved results
- [ ] All three pages use the API

## Phase 6 · Collaboration, innovation, graph
One at a time: workspaces, innovations, saved searches and bookmarks, admin, then Neo4j.

**Done when:**
- [ ] A non-member cannot read a workspace
- [ ] A member cannot open a shared document above their tier
- [ ] One user cannot support an idea twice
- [ ] The graph can be rebuilt from Postgres with one script
- [ ] Frontend no longer queries tables directly (Supabase is used for login only)
- [ ] Table grants to `anon` and `authenticated` are then removed

## Prompt for each step
```
[paste 00-MASTER-CONTEXT-PROMPT.md and the related doc]
We are on Phase <n>, step <n>: <name>.
Here are the current files: <paste them>.
First explain the plan and list the files you will change. Wait for my OK.
Then write the code and tests, and tell me how to run them.
```

## After each step
Update section 6 of the master prompt, commit, and write two lines in your own words about what you learned.
