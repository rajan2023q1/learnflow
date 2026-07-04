# Deployment Review — LearnFlow to Google Cloud Run + Neon Postgres

**Date:** 2026-07-04
**Operator:** Rajan (`rajan@rathinamtrainers.com`)
**Objective:** Deploy the app (FastAPI `backend/` + Vite/React `frontend/`) as **two** Cloud Run services backed by a Neon Postgres database, with secrets in Secret Manager, Alembic-managed schema, and correct cross-domain auth cookies.

- **GCP project:** `student-demos-501415`
- **Region:** `us-central1`
- **Services:** `learnflow-backend` (FastAPI, honors `$PORT`), `learnflow-frontend` (nginx on 8080)

> Note on secrets: no secret values (Neon URL, JWT PEMs) were ever printed to the terminal or captured in this document. Only schemes/hosts (masked) and byte counts were inspected.

---

## Phase 0 — Read-only investigation (before creating any cloud resources)

### 0.1 gcloud state + inputs

**Command**
```bash
wc -c /tmp/neon-db-url.txt
gcloud config get-value account
gcloud config get-value project
gcloud run services list --region us-central1 --project student-demos-501415
gcloud artifacts repositories list --project student-demos-501415
gcloud secrets list --project student-demos-501415
```

**Output (abridged)**
```
wc: /tmp/neon-db-url.txt: No such file or directory
rajan@rathinamtrainers.com
student-demos-501415
NAME            URL
learnflow-auth  https://learnflow-auth-ic4ebcthmq-uc.a.run.app
REPOSITORY               FORMAT  LOCATION
cloud-run-source-deploy  DOCKER
(no secrets)
```

**Analysis**
- gcloud authenticated to the correct project; region defaulting handled explicitly per-command.
- **The Neon URL file was missing** — it had been deleted at the end of the previous task, and the new path (`/tmp/neon-db-url.txt`) had never been created. Hard blocker for the DB steps.
- A leftover `learnflow-auth` service from the previous single-service task existed (same app). The new plan uses two differently-named services.
- Existing `cloud-run-source-deploy` Artifact Registry repo present → reusable; no new repo needed.
- No secrets yet → all three (`database-url`, `jwt-private-key`, `jwt-public-key`) would be created fresh.

### 0.2 How the frontend consumes the API URL + prod key behavior

**Command**
```bash
grep -rn "VITE_\|import.meta.env\|API_BASE\|fetch(" frontend/src
cat frontend/.env.example
grep -rn "production\|environment\|raise" backend/app/config.py backend/app/jwt_service.py
```

**Output (key lines)**
```
frontend/src/api/auth.ts:11:const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000')...
backend/app/jwt_service.py:59:    if settings.environment == "production":
backend/app/jwt_service.py:60:        raise RuntimeError("RS256 keys not configured...")
```

**Analysis**
- Frontend reads `VITE_API_BASE_URL` — a **build-time** Vite inline. It must be supplied as a Docker **build arg**, not a runtime env var. The existing `frontend/Dockerfile` had no such arg → needed editing.
- `jwt_service.py:59` confirms the app **refuses to auto-generate keys** under `ENVIRONMENT=production` → must supply `JWT_PRIVATE_KEY`/`JWT_PUBLIC_KEY` (inline PEM, takes precedence over file paths).

### 0.3 Alembic wiring

**Command**
```bash
find migrations -type f
grep -n "url\|asyncpg\|psycopg\|_sync_url" migrations/env.py
grep -n "ARG\|npm run build" frontend/Dockerfile
```

**Output (key lines)**
```
migrations/versions/abb520c48034_initial_schema.py
29:def _sync_url(url: str) -> str:
30:    return url.replace("+aiosqlite", "").replace("+asyncpg", "+psycopg2")
13:RUN npm run build          # (no ARG present)
```

**Analysis — two gotchas surfaced:**
1. **Alembic runs synchronously via psycopg2** (`_sync_url` rewrites `+asyncpg` → `+psycopg2`), but **`psycopg2` is not in `requirements.txt`** (runtime uses asyncpg). Running `alembic upgrade head` therefore needs `psycopg2-binary` installed locally, one-off, outside the runtime image.
2. Frontend `Dockerfile` needs an `ARG VITE_API_BASE_URL` + `ENV` before `npm run build`.

---

## Phase 1 — Decisions confirmed with operator

Asked (and received) three decisions before creating cloud resources:

| Question | Answer |
|---|---|
| Project / region | `student-demos-501415` / `us-central1` (confirmed) |
| Cross-domain refresh cookie | "You decide" → chose **`SameSite=None; Secure`** (env-only, CORS locked to frontend origin) |
| Old `learnflow-auth` service | **Delete it** |

Later, a fourth decision arose (DB already had a schema): **Drop all & re-migrate (clean)**.

**Analysis of the cookie decision:** frontend and backend live on different `*.run.app` domains, so a `SameSite=Lax` cookie would never ride cross-site fetches → silent refresh broken. `SameSite=None; Secure` is the standard split-domain SPA fix; it's env-only (no auth code change), and the CSRF surface is contained because CORS `allow_credentials` is locked to exactly the frontend origin and the app already has refresh-token reuse detection. The stronger-but-heavier alternative (same-origin nginx proxy) was offered and declined implicitly.

---

## Phase 2 — Prep that doesn't need the Neon URL

### 2.1 Enable API + delete old service

**Command**
```bash
gcloud services enable secretmanager.googleapis.com --project student-demos-501415
gcloud run services delete learnflow-auth --region us-central1 --project student-demos-501415 --quiet
```
(`run`, `cloudbuild`, `artifactregistry` were already enabled from the prior task.)

**Output**
```
Operation "operations/acat.p2-...-a12249d52fc3" finished successfully.
Deleted service [learnflow-auth].
```

**Analysis** — Secret Manager now enabled; old single-service deployment removed as approved. Clean slate for the two-service layout.

### 2.2 Generate RS256 keypair → Secret Manager

**Command**
```bash
# generate PKCS8 private / SPKI public into scratchpad (matches app's key format)
python - <<'PY'
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
# write jwt_private.pem (PKCS8) + jwt_public.pem (SubjectPublicKeyInfo)
PY
gcloud secrets create jwt-private-key --replication-policy=automatic --data-file=.../jwt_private.pem
gcloud secrets create jwt-public-key  --replication-policy=automatic --data-file=.../jwt_public.pem
gcloud projects add-iam-policy-binding student-demos-501415 \
  --member="serviceAccount:914908131774-compute@developer.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor" --condition=None
rm -f .../jwt_private.pem .../jwt_public.pem
```

**Output**
```
generated keypair (PKCS8 private / SPKI public)
Created version [1] of the secret [jwt-private-key].
Created version [1] of the secret [jwt-public-key].
granted secretAccessor to runtime SA
```

**Analysis** — Fresh keys generated in the **PKCS8 (private) / SPKI (public)** formats the app's loader expects (verified against `scripts/generate_keys.py`). PEMs stored only in Secret Manager; local copies deleted immediately. The Cloud Run runtime service account (default compute SA) was granted `secretmanager.secretAccessor` at project level so `--set-secrets` can mount them.

### 2.3 Frontend build-arg wiring

Edited `frontend/Dockerfile` to add before `npm run build`:
```dockerfile
ARG VITE_API_BASE_URL=http://localhost:8000
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
```
Created `frontend/cloudbuild.yaml` — a `docker build --build-arg VITE_API_BASE_URL=${_API_BASE_URL} -t ${_IMAGE} .` step + `images:` push, driven by `_API_BASE_URL` / `_IMAGE` substitutions.

**Analysis** — `gcloud run deploy --source` cannot pass Docker build args, so a Cloud Build config is the repeatable way to bake the backend URL into the SPA at build time.

---

## Phase 3 — Database (needed the Neon URL)

Operator re-created `/tmp/neon-db-url.txt` (124 bytes).

### 3.1 Create `database-url` secret

**Command**
```bash
head -c 13 /tmp/neon-db-url.txt          # scheme sanity only
printf '%s' "$(cat /tmp/neon-db-url.txt)" > scratch/dburl.txt   # strip trailing newline
gcloud secrets create database-url --replication-policy=automatic --data-file=scratch/dburl.txt
```

**Output**
```
postgresql://...
bytes: 124  -> trimmed bytes: 122
Created version [1] of the secret [database-url].
```

**Analysis** — Raw file had 2 trailing newline bytes; trimmed to a clean single-line value before storing (a stray newline in `DATABASE_URL` would break the connection string). Scheme is `postgresql://` — the backend's `_normalize_db_url()` rewrites it to `postgresql+asyncpg://` and forces `ssl=require` at runtime, so the raw Neon URL is correct as-is.

### 3.2 Validate URL + install migration driver

**Command**
```bash
# confirm no trailing CR/space; show masked host; show what env.py's _sync_url produces
python - scratch/dburl.txt   # -> last char 'e', has CR: False, host: ep-billowi…, has sslmode: True
pip install -q psycopg2-binary
```

**Output**
```
last char repr: 'e'   | has CR: False | has trailing space: False
scheme: postgresql | host: ep-billowi… | has sslmode: True
sync driver scheme: postgresql (psycopg2 handles sslmode natively)
psycopg2 2.9.12
```

**Analysis** — URL is clean and includes `sslmode=require` (fine for psycopg2, which speaks libpq natively). `psycopg2-binary` installed **into the local venv only**, purely for the migration step — deliberately not added to the runtime image (which uses asyncpg).

### 3.3 First migration attempt — FAILED (informative)

**Command**
```bash
DATABASE_URL=<neon> alembic upgrade head
```

**Output (abridged)**
```
sqlalchemy.exc.ProgrammingError: (psycopg2.errors.DuplicateTable)
  relation "login_attempts" already exists
public tables: ['email_verification_tokens','login_attempts','password_reset_tokens',
                'refresh_tokens','throttle_hits','users']   # but NO alembic_version
```

**Analysis** — The Neon DB **already had the full schema** — auto-created by the *previous* task's `learnflow-auth` deploy (which ran with `db_auto_create=true` against this same database), but with **no `alembic_version` stamp**. Alembic tried to re-`CREATE TABLE` → duplicate. This is a genuine fork requiring an operator decision (stamp vs. clean re-migrate), since one option is destructive. Operator chose **drop & re-migrate**.

### 3.4 Clean re-migrate

**Command**
```bash
# DROP SCHEMA public CASCADE; CREATE SCHEMA public;
DATABASE_URL=<neon> alembic upgrade head
# verify tables + version + row count
```

**Output**
```
public schema reset
INFO ... Running upgrade  -> abb520c48034, initial schema
tables: ['alembic_version','email_verification_tokens','login_attempts',
         'password_reset_tokens','refresh_tokens','throttle_hits','users']
alembic_version: abb520c48034   | users rows: 0
```

**Analysis** — Schema dropped and rebuilt **via the migration itself** (so the migration DDL is genuinely exercised against Neon, not just stamped). `alembic_version=abb520c48034` confirms Alembic now tracks the DB; `DB_AUTO_CREATE=false` in prod is therefore safe. Only the previous task's throwaway test user was destroyed.

---

## Phase 4 — Backend deploy

**Command**
```bash
gcloud run deploy learnflow-backend --source ./backend --region us-central1 \
  --project student-demos-501415 --allow-unauthenticated \
  --set-env-vars ENVIRONMENT=production,DEBUG=false,DB_AUTO_CREATE=false,TRUST_PROXY=true,COOKIE_SAMESITE=none,COOKIE_SECURE=true \
  --set-secrets DATABASE_URL=database-url:latest,JWT_PRIVATE_KEY=jwt-private-key:latest,JWT_PUBLIC_KEY=jwt-public-key:latest
```

**Output**
```
revision [learnflow-backend-00001-m8t] ... serving 100 percent of traffic.
Service URL: https://learnflow-backend-914908131774.us-central1.run.app
```

**Verification**
```bash
curl $BE/health                # {"status":"ok"}  HTTP 200
curl -X POST $BE/auth/register # HTTP 201, email_verified:false
```

**Analysis** — Cloud Build (using `backend/Dockerfile`) succeeded on the first try — the build service-account IAM roles granted in the previous task were still in place. `/health` 200 and a successful `register` (a Neon write) together prove: asyncpg+TLS connectivity to Neon, and that the RS256 keys loaded from secrets (prod mode would `RuntimeError` on startup otherwise).

---

## Phase 5 — Frontend build + deploy

**Command**
```bash
gcloud builds submit frontend --config frontend/cloudbuild.yaml \
  --substitutions _API_BASE_URL=$BE,_IMAGE=us-central1-docker.pkg.dev/student-demos-501415/cloud-run-source-deploy/learnflow-frontend:latest
gcloud run deploy learnflow-frontend --image $IMAGE --region us-central1 --port 8080 --allow-unauthenticated
```

**Output**
```
Build 0896f3f9-... SUCCESS (37S)
revision [learnflow-frontend-00001-hrp] ... serving 100 percent of traffic.
Service URL: https://learnflow-frontend-914908131774.us-central1.run.app
```

**Analysis** — Image built with `VITE_API_BASE_URL=<backend URL>` compiled in, pushed to Artifact Registry, then deployed by digest. Served on port 8080 per the nginx config.

---

## Phase 6 — CORS/cookie coupling (second backend pass)

**Command**
```bash
gcloud run services update learnflow-backend --region us-central1 \
  --update-env-vars 'CORS_ORIGINS=["<frontend>"],FRONTEND_URL=<frontend>'
gcloud run services describe learnflow-backend --format="value(...env[].name)"
```

**Output**
```
revision [learnflow-backend-00002-cld] ... serving 100 percent of traffic.
ENVIRONMENT;DEBUG;DB_AUTO_CREATE;TRUST_PROXY;COOKIE_SAMESITE;COOKIE_SECURE;DATABASE_URL;JWT_PRIVATE_KEY;JWT_PUBLIC_KEY;CORS_ORIGINS;FRONTEND_URL
```

**Analysis** — `--update-env-vars` adds the two new vars while preserving the existing env vars and mounted secrets (revision `00002`). This two-pass order is required because the frontend URL doesn't exist until Phase 5, and CORS must name the exact frontend origin for credentialed requests. The single-origin `CORS_ORIGINS` value contains no comma, so gcloud's comma-delimited parsing is safe.

---

## Phase 7 — End-to-end verification

### 7.1 Frontend + bundle + CORS preflight

**Output**
```
frontend index: HTTP 200, id="root"
SPA fallback (/some/client/route): HTTP 200
main asset /assets/index-DqXamy1C.js -> backend URL present in bundle
OPTIONS /auth/login: HTTP 200
  access-control-allow-origin: https://learnflow-frontend-...run.app
  access-control-allow-credentials: true
  access-control-allow-methods: GET, POST, OPTIONS
```

**Analysis** — Static serving, SPA fallback, baked-in API URL, and credentialed CORS preflight all correct.

### 7.2 Auth lifecycle

**Output**
```
register (Origin: FE)        -> HTTP 201
verify-email (token from logs) -> HTTP 200
login (Origin: FE)           -> HTTP 200
  set-cookie: lf_refresh=...; HttpOnly; Max-Age=604800; Path=/auth; SameSite=none; Secure
  access-control-allow-credentials: true
  access-control-allow-origin: https://learnflow-frontend-...run.app
  JWT: alg=RS256, iss=learnflow, aud=learnflow-api
```

**Analysis** — Full flow works against Neon through the deployed backend. The refresh cookie carries `SameSite=None; Secure; HttpOnly; Path=/auth` — the exact attributes needed for cross-domain refresh. Verification token had to be pulled from Cloud Run logs because the app uses a dev email logger (no real provider yet).

### 7.3 Cross-site refresh

**First attempt — HTTP 401 (test error, not a bug):**
Calling `/auth/refresh` twice with the same cookie: the first call rotated the token, the second reused the now-invalid token → 401. This is the **refresh-token reuse detection working as designed**.

**Clean retry — HTTP 200:**
```bash
curl -c jar POST /auth/login   # fresh cookie into jar
curl -b jar POST /auth/refresh  # single call
# -> status 200, new access_token present, expires_in 900
```

**Analysis** — With a single fresh cookie, cross-site refresh returns 200 + a new 15-minute access token. Confirms the `SameSite=None` cookie is accepted cross-origin and the rotation flow is healthy.

---

## Phase 8 — Cleanup

**Command**
```bash
# TRUNCATE users, refresh_tokens, email_verification_tokens, password_reset_tokens,
#          login_attempts, throttle_hits CASCADE
rm -f scratch/{dburl.txt,login_*,refresh*.json,jar.txt,e2e_*}
gcloud run services list --region us-central1
git status --porcelain
```

**Output**
```
users after purge: 0 | alembic_version intact: abb520c48034
(scratch cleaned)
learnflow-backend   https://learnflow-backend-ic4ebcthmq-uc.a.run.app
learnflow-frontend  https://learnflow-frontend-ic4ebcthmq-uc.a.run.app
 M frontend/Dockerfile
?? frontend/cloudbuild.yaml
```

**Analysis** — All probe/e2e test rows purged; DB is pristine (0 users) with schema + Alembic stamp intact. Local secret scratch files deleted. `gcloud` lists the services under their alternate `…-ic4ebcthmq-uc.a.run.app` alias — this is the **same** service as the `…-914908131774…` form (Cloud Run exposes two equivalent URLs); the tested/baked URL remains valid. Working tree has only the (non-secret) `frontend/Dockerfile` edit + new `cloudbuild.yaml`.

---

## Final state

| Item | Value |
|---|---|
| Backend | https://learnflow-backend-914908131774.us-central1.run.app |
| Frontend | https://learnflow-frontend-914908131774.us-central1.run.app |
| Secrets | `database-url`, `jwt-private-key`, `jwt-public-key` |
| DB schema | Alembic `abb520c48034`, 0 rows |
| Backend env | prod, `DB_AUTO_CREATE=false`, `TRUST_PROXY=true`, `COOKIE_SAMESITE=none`, `COOKIE_SECURE=true`, CORS→frontend |

## Outstanding follow-ups
1. `/tmp/neon-db-url.txt` still on disk (contains DB credentials; already in Secret Manager) → recommend `rm`.
2. Uncommitted: `frontend/Dockerfile` (added build arg) + `frontend/cloudbuild.yaml`.
3. `psycopg2-binary` installed in local `.venv` for migrations only; consider a dev/migration requirements file for CI reproducibility.
4. Email is still the dev logger (verification links land in Cloud Run logs) — wire up a real provider (SES/SendGrid) for a true production flow.
