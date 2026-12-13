# 03 · Login, Roles and Security

## 1. Words
- **Authentication:** who are you?
- **Authorisation (RBAC):** what may your role do?
- **JWT / access token:** a signed pass that Supabase gives the browser after login.

## 2. Fix these first
These come from reading the current code.

| # | Issue | Why it matters | Fix |
|---|---|---|---|
| 1 | The frontend only blocks non-public downloads for **signed-out** users | Any signed-in citizen may be able to read `Government-Only` rows | Check the RLS rules (below) |
| 2 | No RLS script for `repository_documents` is in the repo | Cannot tell who can read or insert documents | Check, then write one |
| 3 | The upload form lets the user choose any tier | Anyone could publish as `Government-Only` | Service decides what each role may set |
| 4 | `.gitignore` does not exclude `backend/env/` | Your Python environment could be committed | Add `env/` and `__pycache__/` |
| 5 | Invite-by-name searches `profiles`, but its rules allow reading only your own row (admins read all) | Inviting likely fails for normal users | Move invite to a backend endpoint |

Check 1 and 2:
```sql
select relrowsecurity from pg_class where oid = 'public.repository_documents'::regclass;
select policyname, cmd, roles, qual, with_check from pg_policies
where tablename = 'repository_documents';
```
If RLS is `false`, or a `SELECT` rule says `true`, restricted documents are readable by anyone allowed to query the table.

## 3. How login works (Planned)
```mermaid
sequenceDiagram
  participant B as React
  participant S as Supabase Auth
  participant F as FastAPI
  participant P as Postgres
  B->>S: email + password
  S-->>B: access token
  B->>F: request with "Authorization: Bearer <token>"
  F->>S: fetch public keys (cached)
  F->>F: verify signature, expiry, issuer, audience
  F->>P: select role from profiles where id = token.sub
  F-->>B: data allowed for that role
```
FastAPI never sees or stores passwords.

**Token checks** (`core/security.py`):
- Keys: `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`
- Issuer `iss` = `<SUPABASE_URL>/auth/v1`, audience `aud` = `authenticated`, not expired
- Allow only the expected algorithm (`ES256` or `RS256`)
- If that key list is empty, your project uses the older shared-secret signing. Switch to signing keys in the Supabase dashboard ([Supabase JWT guide](https://supabase.com/docs/guides/auth/jwts))

**Common mistake:** the token's `role` claim says `authenticated`. That is not your app role. Read the app role from `profiles.role`. Never trust `user_metadata`, because users can edit it.

No token means an anonymous visitor. A **bad** token means `401`, not anonymous.

## 4. Roles
| Role | Meaning | How someone gets it |
|---|---|---|
| (signed out) | Visitor | - |
| `citizen` | Default account | Sign-up (the database trigger sets it, per code comments; trigger SQL is not in the repo) |
| `researcher` | Verified researcher | An admin sets it |
| `policymaker` | Government official | An admin sets it |
| `admin` | Platform manager | An admin, or you in the SQL editor |

A database trigger in `profiles_and_saved_searches_rls.sql` stops users changing their own role.

## 5. What each role may do (proposed)
| Action | Signed out | citizen | researcher | policymaker | admin |
|---|---|---|---|---|---|
| Read `Public` documents | Yes | Yes | Yes | Yes | Yes |
| Read `Restricted` | No | No | Yes | Yes | Yes |
| Read `Government-Only` | No | No | No | Yes | Yes |
| Upload, highest tier allowed | - | Public | Restricted | Government-Only | Government-Only |
| AI search (rate limited) | Public only | Yes | Yes | Yes | Yes |
| Simulations, workspaces, submit ideas | No | Yes | Yes | Yes | Yes |
| Change roles | No | No | No | No | Yes |

Owners can always read their own uploads. To limit officials to their own department later, you would need a department column, which does not exist today.

## 6. Where tiers are enforced
Write the mapping **once** in `core/access.py`, then use it everywhere.

| Place | How |
|---|---|
| Document list and detail | Service passes allowed tiers, the SQL `WHERE` filters |
| File download | Check the document first, then create a short-lived signed URL |
| AI search | Filter **before** retrieving chunks (see doc 04) |
| Workspace documents | Membership **and** tier. Sharing does not raise a member's access |
| Graph and cache | Same tier filter |

```sql
where (access_tier = any(:allowed_tiers) or created_by = :user_id)
```

**RLS warning:** FastAPI's direct database connection normally uses a powerful user that **skips RLS**. Your Python code is then the only guard. Test every role against every tier. Keep RLS on, because the browser still talks to Supabase.

Today the `documents` bucket lets users read only their own folder. Shared downloads therefore need the backend, with the secret key, to create signed URLs after the tier check.

## 7. Secrets
| Variable | Browser? | Notes |
|---|---|---|
| `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` | Yes | Public by design, safe only with RLS |
| `SUPABASE_URL` | Backend | |
| `SUPABASE_SECRET_KEY` (service role) | **Never** | Skips all rules |
| `DATABASE_URL` | **Never** | |
| `GEMINI_API_KEY` | **Never** | |
| `REDIS_URL`, `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | **Never** | |

- Anything starting with `VITE_` is shipped to every visitor.
- `.env` stays out of Git. `.env.example` lists names with no values.
- If a key is ever committed, replace the key. Deleting the file is not enough.
- A scan of the current files found no API keys or `.env` files. Old Git history was not checked.

## 8. Also do
- CORS: allow only your frontend address.
- Limit upload size and accept PDF only at first.
- Do not log tokens, keys or document text.
- Log role changes and non-public downloads.
