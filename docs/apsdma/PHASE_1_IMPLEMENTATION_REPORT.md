# DIGITWIN – Phase 1A Implementation & Verification Report

**Branch:** `feat/apsdma-pilot-readiness` (branched from `apsdma-readiness` `700e439`; `main` untouched at `e9b9836`; frozen application RC preserved at `df41ce9`)  
**Phase Scope:** Phase 1A — Production Architecture, Database Abstraction, Strict Secrets & District RBAC, Distributed Redis Controls, and Linux/TLS Staging Readiness

---

## 1. Final Phase 1 Acceptance Verdict

| Scope | Verdict | Rationale |
| :--- | :---: | :--- |
| **Phase 1A Application Code, Security Guards & Local Automated Verification** | **PASS (Verified Locally)** | `31/31` automated pytest checks passing after final edits (`PYTHONHASHSEED` deterministic cycle check, strict fail-closed secrets/Redis/Postgres guards, full endpoint `district_scope` isolation, multi-worker Redis simulation, SQLite WAL SHA-256 backup/restore, PostgreSQL SQL dialect translation). |
| **Phase 1B External Linux Staging Verification (Docker, PostGIS 3.4, Redis 7, Nginx TLS, OR-Tools CBC)** | **BLOCKED / UNVERIFIED ON WINDOWS HOST** | Local workstation lacks `docker`, `psql`, `redis-server`, and WSL fails with `Wsl/E_ACCESSDENIED`. **PostgreSQL, Redis, Docker, and TLS integrations are NOT claimed complete for live runtime until executed cleanly via the Linux checklist in Section 6.** |

---

## 2. Changes Implemented (Incremental Verified Commits on `feat/apsdma-pilot-readiness`)

1. **`df9ed26` — Deterministic Graph Integrity & Hash-Seed Test Fix:**
   - Canonicalized directed cycle node rotation (`min(c)` first) and sorted cycle output in `CascadeSimulationEngine.validate_graph_integrity()` (`app/core/graph_engine.py`).
   - Hardened `test_legitimate_feedback_cycle_simulation()` (`tests/test_digitwin.py`) across `PYTHONHASHSEED` values (`0`, `1`, `42`, `999`).
2. **`c4938ed` — Fail-Closed Strict Mode & Server-Side District-Scope Isolation:**
   - Added `Settings.validate_startup_security()` (`app/config.py` + `main.py` lifespan): refuses boot in `DIGITWIN_AUTH_MODE=strict` if `DIGITWIN_SECRET_KEY` is missing or `< 32` characters, wildcard `*` appears in CORS, or `UVICORN_WORKERS > 1` / `DIGITWIN_REQUIRE_REDIS=true` without `REDIS_URL`.
   - Added `normalize_scope_token()`, `parse_allowed_scopes()`, `is_scope_permitted()`, `enforce_scope_access()`, and `enforce_asset_ids_scope()` (`app/core/security.py`).
   - Wired server-side jurisdiction checks across `app/routers/assets.py`, `simulation.py`, `optimizer.py`, `export.py`, and `gis.py` (with dataset district provenance tracking added in `app/core/gis_ingestion.py`).
3. **`b9f1122` — Distributed Redis Rate Limiting, Lockouts & JTI Revocation Cache:**
   - Created `app/core/redis_store.py` (`SharedSecurityStore`) backing `RateLimitMiddleware`, `LoginAttemptTracker`, and fast `jti` revocation checks across multiple Uvicorn workers, failing closed (`503`) if Redis fails in `strict` mode.
   - Exposed `shared_rate_limit_backend` in `GET /api/health` (`main.py`) and added `redis>=5.0.0`, `psycopg[binary]>=3.1.0` to `requirements.txt`.
4. **`07293de` — Dual SQLite WAL / PostgreSQL-PostGIS Runtime Abstraction & Versioned Schema Parity:**
   - Refactored `app/database.py` with `UnifiedConnection`/`UnifiedCursor` supporting both WAL SQLite (`?`) and `psycopg` PostgreSQL/PostGIS (`%s`, `ST_SetSRID(ST_MakePoint(...), 4326)`, `schema_migrations`), failing closed (`RuntimeError`) when `DATABASE_URL` targets Postgres without `psycopg` or DB reachability.
   - Updated `app/migrations/001_postgis_schema.sql` and `002_rollback.sql` to add `schema_migrations`, `revoked_tokens`, `imported_features.geojson_geometry`, and `BEFORE UPDATE OR DELETE` PostgreSQL trigger `trg_audit_logs_immutable` (`prevent_audit_mutation()`).
5. **`334fb7b` — Container, Compose, Nginx TLS & Verified WAL Backup/Restore:**
   - Parameterized `UVICORN_WORKERS`, `REDIS_URL`, `DATABASE_URL`, and `NGINX_CONF_FILE` in `Dockerfile`, `docker-compose.yml` (adding `redis:7-alpine`), and `.env.example`.
   - Added ready-to-mount TLS 1.2/1.3 + HSTS reverse proxy config at `deploy/nginx-tls.conf`.
   - Upgraded `scripts/backup_db.py` with `PRAGMA integrity_check` and `.sha256` checksum verification during `create_backup()` and `restore_backup()`.

---

## 3. Architecture Decisions & Trade-Offs

- **Fail-Closed Driver vs Silent Fallback:** When `DATABASE_URL` uses `postgresql://` or `AUTH_MODE=strict` sets `REDIS_URL`/`WORKERS > 1`, the server refuses to start or returns HTTP `503` instead of downgrading silently to local SQLite or in-memory dicts.
- **Explicit Adapter Over Heavy ORM Rewrite:** Refactoring `app/database.py` via `UnifiedConnection` instead of rewriting queries into Cython SQLAlchemy ORM extensions preserves zero-friction execution on Windows hosts (where App Control blocks native `.pyd` extensions) while maintaining parameterized queries and full transaction rollback on PostgreSQL.

---

## 4. Security & District-Isolation Test Matrix (Verified via Automated Suite)

| Test Check | Covered Endpoints / Controls | Expected & Observed Outcome |
| :--- | :--- | :--- |
| **`test_strict_startup_secret_fail_closed`** | `Settings.validate_startup_security()` | Refuses `strict` startup on missing/`<32` char key, `*` CORS, multi-worker without `REDIS_URL`, or unreachable `REDIS_URL` (`RuntimeError`). |
| **`test_strict_mode_all_api_endpoints_enforced`** | Dynamic sweep of all `/api/v1/*` OpenAPI routes | `100%` of non-exempt routes return `401`; `/auth/demo-token` returns `403`. |
| **`test_district_scope_isolation_all_endpoints`** (`bhimavaram` vs `palakollu`/`all`; `Krishna` vs `West Godavari`) | `GET /assets`, `GET /assets/{id}`, `POST /assets/{id}/fault`, `POST /assets/{id}/repair`, `GET /simulation/edges`, `GET /simulation/validate-topology`, `POST /simulation/run`, `POST /simulation/step`, `POST /simulation/reset`, `POST /optimizer/solve`, `POST /optimizer/compare`, `GET /export/report/csv`, `GET /export/report/html`, `POST /gis/validate`, `POST /gis/import/csv`, `GET /gis/datasets`, `GET /gis/features` | Cross-district requests return **`403 Forbidden`** and log `RBAC_DENIED` to `audit_logs`; dataset & asset list calls omit foreign jurisdictions. |
| **`test_redis_shared_multiworker_rate_limit_lockout_and_fail_closed`** | 2 independent FastAPI worker instances sharing one Redis-protocol store | Counter hits `429 Retry-After` across Worker 1 + Worker 2; `5` failed logins split across workers lock both; `jti` revocation propagates across workers; broken Redis in `strict` returns **`503`**. |
| **`test_audit_log_append_only_triggers`** | SQLite `audit_logs` | Direct SQL `UPDATE` & `DELETE` abort with `sqlite3.DatabaseError`. *(PostGIS equivalent `trg_audit_logs_immutable` in `001_postgis_schema.sql` awaits live Postgres run.)* |

---

## 5. Database Compatibility & Backup Verification Results

- **SQLite WAL Mode (Verified Live):** `31/31` tests passed; `schema_migrations` seeded (`001_postgis_schema`); GIS transaction rollback verified (`test_gis_import_failure_transaction_rollback`); WAL backup + `.sha256` integrity check + destructive wipe + clean restore verified (`test_sqlite_backup_and_restore_integrity`).
- **PostgreSQL / PostGIS Adapter (Locally Spy-Tested Only — Live DB Pending):**
  - Verified fail-closed `RuntimeError` when `psycopg` is absent on Windows (`test_postgres_fail_closed_and_dialect_sql_translation`).
  - Verified query translation (`%s` placeholders, boolean `is_active`, `ST_SetSRID(ST_MakePoint(%s, %s), 4326)`, `EXTRACT(EPOCH FROM NOW())`) against an instrumented `FakePgConn` + `UnifiedConnection(is_pg=True)`.
  - Verified DDL object parity between `001_postgis_schema.sql` and `002_rollback.sql`.

---

## 6. Docker / Linux Staging Execution Guide & Unverified External Requirements

**Host Environment Blockers Observed:** `where.exe docker`, `where.exe psql`, `where.exe redis-server` returned not found, `psycopg`/`redis` Python packages are not installed locally, `ortools` C++ DLLs are blocked on Windows (`[WinError 4551]`), and `wsl -l -v` failed with `Wsl/E_ACCESSDENIED`.

**Required Commands on Target Linux Pilot VM Before Declaring Phase 1B Complete:**
```bash
# 1. Configure strict pilot secrets and TLS certs
cp .env.example .env
# Set DIGITWIN_AUTH_MODE=strict, DIGITWIN_SECRET_KEY=<32+ random bytes>, POSTGRES_PASSWORD=<strong pass>
# Set DATABASE_URL=postgresql://digitwin_app:<pass>@postgis:5432/digitwin
# Set REDIS_URL=redis://redis:6379/0 and mount fullchain.pem / privkey.pem in ./deploy/certs/

# 2. Build and start full stack (FastAPI 2 workers + PostGIS 15/3.4 + Redis 7 + Nginx TLS)
docker compose --profile pilot-db --profile pilot-proxy up --build -d
docker compose ps

# 3. Verify OR-Tools CBC, PostGIS backend diagnostics, and Redis rate limiter at runtime
docker compose exec digitwin pytest tests/test_digitwin.py -v
curl -fsS https://<pilot-host>/api/health   # Expect: ortools_available=true, shared_rate_limit_backend="redis", database_backend="postgresql+postgis"

# 4. Verify PostGIS rollback & backup drill
docker compose exec postgis psql -U $POSTGRES_USER -d $POSTGRES_DB -f /app/app/migrations/002_rollback.sql
docker compose exec postgis psql -U $POSTGRES_USER -d $POSTGRES_DB -f /docker-entrypoint-initdb.d/001_postgis_schema.sql
docker compose exec postgis pg_dump -U $POSTGRES_USER $POSTGRES_DB > pilot_backup.sql
```

---

## 7. Known Phase 1 Limitations
1. **Live External Services Unexecuted:** PostgreSQL/PostGIS runtime execution, Redis multi-container stress, Nginx TLS 1.3 handshake, and Linux OR-Tools CBC execution await an external Linux staging server.
2. **Spatial Geometries in `db_save_gis_dataset`:** Polygon/LineString features currently insert PostGIS `geom` from centroid `ST_MakePoint(lng, lat)` alongside full JSON in `geojson_geometry`; full `ST_GeomFromGeoJSON` polygon indexing and PostGIS spatial overlay queries belong to **Phase 3**.
3. **Standalone Auth Store:** Uses PBKDF2 local `users` table without NIC/Government SSO/OIDC federation.
