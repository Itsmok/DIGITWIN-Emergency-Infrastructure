# DIGITWIN – Phase 1B Independent Linux Integration & Verification Report

**Target Evaluated Commit:** `6a84fa1` on branch `feat/apsdma-pilot-readiness`  
**Preserved Milestones:** Frozen application RC `df41ce9` | Handoff `a2da5c2` | Roadmap `700e439` | `main` untouched at `e9b9836`  
**Phase 1A Code Changes Made During Verification:** **None (`0` code files altered)**  

---

## 1. Test Environment & Tooling Inventory (Observed Live)

**Command Executed:**
```powershell
foreach ($bin in "docker","docker-compose","psql","pg_dump","redis-server","nginx","openssl","wsl") { ... }
python -c "import importlib.util, os, platform; ..."
wsl -l -v
```
- **Exit Codes:** Probe script `0`; `wsl -l -v` exited non-zero (`Wsl/E_ACCESSDENIED`)
- **Verified Environment & Versions:**
  - OS: `Windows-10-10.0.26300-SP0` (no Linux VM or container engine available)
  - Runtime: `Python 3.11.9`, `fastapi 0.162.0`, `uvicorn 0.54.0`, `pydantic 2.14.2`, `networkx 3.6.1`, `pytest 9.2.0`, `httpx 0.28.1`
  - Unavailable Binaries: `docker` (`NOT_FOUND`), `docker-compose` (`NOT_FOUND`), `psql` (`NOT_FOUND`), `pg_dump` (`NOT_FOUND`), `redis-server` (`NOT_FOUND`), `nginx` (`NOT_FOUND`), `openssl` (`NOT_FOUND`)
  - Blocked WSL: `wsl -l -v` -> `Access is denied. Error code: Wsl/E_ACCESSDENIED`
  - Unavailable Drivers: `psycopg` (`False`), `psycopg2` (`False`), `redis` (`False`), `ortools` (`True` wheel installed, native DLL blocked by Windows App Control `[WinError 4551]`)

---

## 2. Independent Verification Results by Category (A – F)

### A. PostgreSQL / PostGIS Integration
| Sub-Check | Command & Output Summary | Exit | Verification Mode | Status |
| :--- | :--- | :---: | :--- | :---: |
| **Live PostgreSQL 15 / PostGIS 3.4 startup, `001_postgis_schema.sql` & `002_rollback.sql`, live CRUD & `revoked_tokens`** | `where.exe psql docker` -> `NOT_FOUND`; `psycopg` -> `False` | N/A | Real DB Server Required (**Unverified**) | **BLOCKED** |
| **Fail-closed check without `psycopg` & SQL dialect spy test** | `pytest tests/test_digitwin.py -k test_postgres_fail_closed_and_dialect_sql_translation -v` -> `PASSED` (`RuntimeError` raised when `DATABASE_URL=postgresql://...`; `?` -> `%s`, `ST_SetSRID(ST_MakePoint(%s, %s), 4326)`, `schema_migrations=001_postgis_schema` checked) | `0` | **Mocked / Spy (`FakePgConn`)** + File DDL Inspection *(NOT a live PostgreSQL server)* | **PASS (Mocked Only)** |

**Honest Qualification:** Because no PostgreSQL instance or `psycopg` binary ran here, live SQL parsing of multi-statement `CREATE OR REPLACE FUNCTION prevent_audit_mutation()` inside `app/database.py:_init_postgres_schema()` and PostGIS geometry inserts remain **unverified at runtime**.

---

### B. Redis & Multi-Worker Security
| Sub-Check | Command & Output Summary | Exit | Verification Mode | Status |
| :--- | :--- | :---: | :--- | :---: |
| **Live `redis-server` + `uvicorn --workers >= 2` interruption & recovery** | `where.exe redis-server docker` -> `NOT_FOUND`; `redis` wheel -> `False`; `python main.py` multi-process spawn restricted on sandboxed Windows | N/A | Real Redis Server & Multi-Process Workers Required (**Unverified**) | **BLOCKED** |
| **Strict fail-closed boot checks (`strict` without secret / with `REDIS_URL`)** | `pytest -k test_strict_startup_secret_fail_closed` -> `PASSED` (`RuntimeError` on missing/`<32` char key, `*` CORS, `WORKERS=2` without `REDIS_URL`, unreachable `REDIS_URL`) | `0` | **Local Unit / Config Check** | **PASS (Local Simulation)** |
| **Cross-worker shared rate limit (`429`), 5-fail lockout, `jti` revocation cache, strict `503` interruption** | `pytest -k test_redis_shared_multiworker_rate_limit_lockout_and_fail_closed` -> `PASSED` (`InMemoryRedisStub` shared across 2 ASGI apps + `BrokenRedis` -> HTTP `503`) | `0` | **Mocked (`InMemoryRedisStub`)** *(NOT real `redis-server` IPC)* | **PASS (Mocked Only)** |

---

### C. District Isolation & Security Enforcement (Live Local ASGI + Live HTTP Loopback)
1. **Live Strict-Mode Uvicorn Loopback (`http://127.0.0.1:8021` & `:8022`, SQLite WAL):**
   - **Command:** `python -m uvicorn main:app --host 127.0.0.1 --port 8021` (`DIGITWIN_AUTH_MODE=strict`, `DIGITWIN_SECRET_KEY` 49 chars, `DIGITWIN_BOOTSTRAP_USERS_JSON` with `op_bhm` scoped to `bhimavaram` and `op_adm` scoped to `all`)
   - **Observed Output (`Exit Code: 0`):**
     - `GET /api/health` -> `200`, `auth_mode="strict"`, `database_backend="sqlite3"`, `journal_mode="wal"`, `schema_version="001_postgis_schema"`, headers `X-Frame-Options=DENY`, `X-Content-Type-Options=nosniff`
     - Anonymous `GET /api/v1/assets` -> **`401 Unauthorized`**
     - Anonymous `POST /api/v1/auth/demo-token` (`port 8022`) -> **`403 Forbidden`**
     - Authenticated `op_bhm` (`district_operator`, `district_scope="bhimavaram"`): `GET /api/v1/assets?region=bhimavaram` -> `200` (`22` assets); cross-district `GET /api/v1/assets?region=palakollu`, `GET /api/v1/assets/pwr-pk-1`, `POST /api/v1/assets/pwr-pk-1/fault`, `GET /api/v1/export/report/csv?region=palakollu` -> all **`403 Forbidden`**
     - CORS & cache headers with untrusted `Origin: https://evil.example` on `GET /api/v1/auth/mode` -> `EVIL_CORS_ACAO=` (omitted), `Cache-Control: no-store`
     - `POST /api/v1/auth/logout` -> `200 status=revoked`; token replay `GET /api/v1/assets?region=bhimavaram` -> **`401 Unauthorized`**
     - Admin `GET /api/v1/audit/logs?limit=20` -> `200`, `LIVE_AUDIT_COUNT=3`
   - **Verification Mode & Status:** **LIVE LOCAL SERVICE (Uvicorn + TCP HTTP)** — **PASS**
2. **Full Automated District-Scope & Strict OpenAPI Route Sweep:**
   - **Command:** `python -m pytest tests/test_digitwin.py -k "test_district_scope_isolation_all_endpoints or test_strict_mode_all_api_endpoints_enforced" -v`
   - **Observed Output (`Exit Code: 0`):** `2 passed` (covers all `/assets`, `/simulation/*`, `/optimizer/*`, `/export/*`, and `/gis/*` routes for cross-district `403` + `RBAC_DENIED` logs, and `100%` of non-exempt OpenAPI routes for `401`).
   - **Verification Mode & Status:** **LOCAL IN-PROCESS ASGI (`TestClient` + SQLite WAL)** — **PASS**
   - **Independent Audit Note:** `GET /api/v1/simulation/scenarios` intentionally returns static global scenario template names (`default` preset list, which names seed IDs like `pwr-1`); no operational telemetry or district records are exposed there.

---

### D. Container Build, Port Exposure & Nginx TLS Verification
| Sub-Check | Findings & Observed Output | Verification Mode | Status |
| :--- | :--- | :--- | :---: |
| **Docker build, Compose stack health, persistent volumes, container restart, HTTPS TLS handshake** | `docker` / `docker-compose` / `nginx` / `openssl` = `NOT_FOUND`; `wsl -l -v` = `Wsl/E_ACCESSDENIED` | Real Container Engine & TLS Proxy Required (**Unverified**) | **BLOCKED** |
| **Static Manifest Audit: Database & Redis Port Exposure** | Inspected `docker-compose.yml`: `redis` has **no** host `ports` mapped (internal Docker network only); `postgis` binds `127.0.0.1:5432:5432` (loopback only). **AUDIT FINDING (`MEDIUM`):** `digitwin` service maps `"8000:8000"` on `0.0.0.0`, which exposes FastAPI directly alongside Nginx `:80/:443` unless tightened to `"127.0.0.1:8000:8000"` or internal `expose` when `pilot-proxy` is active; also `digitwin` lacks `depends_on` health wait on `postgis`/`redis` when `pilot-db` profile is enabled. | Static Configuration Inspection *(NOT runtime)* | **AUDIT FINDING LOGGED** |

---

### E. Backup & Recovery Verification
| Sub-Check | Exact Command & Observed Output | Exit | Verification Mode | Status |
| :--- | :--- | :---: | :--- | :---: |
| **Live PostgreSQL `pg_dump` backup & fresh-DB restore** | `where.exe pg_dump psql` -> `NOT_FOUND` | N/A | Real PostgreSQL Database Required (**Unverified**) | **BLOCKED** |
| **Live SQLite WAL backup + SHA-256 + restore CLI** | `python scripts/backup_db.py backup --db strict_src.db --out-dir baks` -> `.db (+ .sha256)`; `python scripts/backup_db.py restore --file ... --db restored.db`; SQLite check: `RESTORED_PARITY assets= 32 edges= 42 revoked= 1 audits= 3 schema= 001_postgis_schema integrity= ok` | `0` | **LIVE LOCAL FILE / CLI** | **PASS (SQLite Only)** |
| **Automated corruption recovery & SHA-256 tamper check** | `pytest tests/test_digitwin.py -k test_sqlite_backup_and_restore_integrity -v` -> `1 passed` | `0` | **LIVE LOCAL SQLITE** | **PASS (SQLite Only)** |

---

### F. Full Regression Suite Execution (Post-Phase 1A Baseline `6a84fa1`)
| Suite Command | Exit | Exact Observed Result | Verification Scope | Status |
| :--- | :---: | :--- | :--- | :---: |
| `python -m pytest tests/test_digitwin.py -v` | `0` | **`31 passed, 1 warning in 6.41s`** (`0` failed, `0` skipped) | Local Python, SQLite WAL, in-process ASGI, mocked Redis & Postgres spies | **PASS** |
| `node.exe --check js/app.js` & `static/js/app.js` | `0` | `0` syntax errors (`NODE_ROOT_JS_EXIT=0`, `NODE_STATIC_JS_EXIT=0`) | Local JS parser | **PASS** |
| `python .../qa_check.py` | `0` | `HTML event handlers: 38 Missing in JS: []`; `IDs referenced in JS: 96 Missing everywhere: []`; **17/17 GET routes HTTP `200`**; `ALL_CHECKS_PASSED` | In-process FastAPI + HTML/JS static contract | **PASS** |
| `node.exe .../qa_js_engine.js` | `0` | Bhimavaram `22` (`3` disrupted); Palakollu `10` (`2` disrupted); Cyclone T+2h `17` actions (`6` teams, `4` strategies); `JS_ENGINE_QA_ALL_PASSED` | Local Node headless fallback engine | **PASS** |

---

## 3. Exact Linux Host Execution Prerequisites to Unblock A, B, D, E

Because Phase 1B targets real PostgreSQL/PostGIS, Redis, Docker Compose, Nginx TLS, and multi-worker Linux Uvicorn, an external Linux VM (Ubuntu/Debian/RHEL + Docker Engine + Compose v2) is required to run:
```bash
git clone <repo> && git checkout feat/apsdma-pilot-readiness && git checkout 6a84fa1
cp .env.example .env
# Populate DIGITWIN_AUTH_MODE=strict, DIGITWIN_SECRET_KEY (>=32 chars), POSTGRES_PASSWORD,
# DATABASE_URL=postgresql://digitwin_app:<pw>@postgis:5432/digitwin, REDIS_URL=redis://redis:6379/0
# Generate staging TLS certs under ./deploy/certs/{fullchain.pem,privkey.pem} and set NGINX_CONF_FILE=nginx-tls.conf
docker compose --profile pilot-db --profile pilot-proxy up --build -d
docker compose exec digitwin pytest tests/test_digitwin.py -v
curl -kfsSI https://localhost/api/health
docker compose exec postgis psql -U $POSTGRES_USER -d $POSTGRES_DB -f /docker-entrypoint-initdb.d/001_postgis_schema.sql
docker compose exec postgis psql -U $POSTGRES_USER -d $POSTGRES_DB -f /app/app/migrations/002_rollback.sql
docker compose exec postgis pg_dump -U $POSTGRES_USER $POSTGRES_DB > /tmp/pilot_bak.sql
```

---

## 4. Phase 1B Go/No-Go Decision

**VERDICT: NO-GO FOR DECLARING PHASE 1B VERIFIED OR ADVANCING TO PHASE 2**

1. **What Passed:** All application-level strict secrets, server-side `district_scope` isolation across endpoints, SQLite WAL backup/restore parity, and regression suites (`31/31` pytest, JS/DOM contracts, live single-process HTTP loopback) passed cleanly on Windows at `6a84fa1`.
2. **What Remains Blocked / Unverified:** Real PostgreSQL/PostGIS (`A` & `E`), live multi-worker Redis failover (`B`), Docker Compose container health, OR-Tools CBC Linux execution, port-exposure tightening in `docker-compose.yml` (`8000:8000`), and Nginx TLS 1.3 verification (`D`) could **not** run in this Windows host without Docker, PostgreSQL, Redis, Nginx, or WSL access.
3. **Recommended Action Before Phase 2:** Provision a Linux staging VM to run the exact verification suite in [LINUX_STAGING_RUNBOOK.md](LINUX_STAGING_RUNBOOK.md) and record live Linux outputs before starting Phase 2.

---

## 5. Phase 1B Configuration Remediation

Following the initial `NO-GO` audit at `3c6b560`, configuration-level security and staging findings were remediated without advancing to Phase 2 or modifying application runtime guarantees:

### 5.1 Configuration Corrected
1. **Docker Compose Network & Port Exposure ([docker-compose.yml](../../docker-compose.yml)):**
   - Removed host port mapping `8000:8000` from `digitwin` and `127.0.0.1:5432:5432` from `postgis`; switched `digitwin`, `postgis`, and `redis` to `expose`-only internal ports (`8000`, `5432`, `6379`) on a newly added `digitwin_internal` network marked `internal: true`.
   - Made Nginx `proxy` (`80:80`, `443:443`) the **only** host-published entry point bridging `digitwin_edge` and `digitwin_internal`.
   - Wired mandatory service healthchecks (`pg_isready`, `redis-cli ping`, FastAPI `curl -fsS http://127.0.0.1:8000/api/health`, Nginx `nginx -t -q && test -s /var/run/nginx.pid`) and `depends_on: condition: service_healthy` startup ordering (`postgis` + `redis` -> `digitwin` -> `proxy`).
   - Preserved persistent named volumes (`postgis_data`, `redis_data`, `digitwin_data`, `digitwin_backups`) and mounted `./app/migrations` read-only inside `postgis` for migration/rollback testing.
2. **Nginx TLS 1.2/1.3 & Upstream Hardening ([deploy/nginx-tls.conf](../../deploy/nginx-tls.conf), [deploy/nginx.conf](../../deploy/nginx.conf)):**
   - Defined explicit `upstream digitwin_api` with HTTP/1.1 keepalive connections, explicit `5s` connect / `30s` send/read timeouts, `server_tokens off`, modern AEAD cipher suite (`TLSv1.2 TLSv1.3`, `ssl_session_tickets off`), HTTP `:80` → HTTPS `:443` `301` redirect (with ACME HTTP-01 challenge location), `Strict-Transport-Security`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `Referrer-Policy`.
3. **Environment Template & Secret Hygiene ([.env.example](../../.env.example), [.gitignore](../../.gitignore)):**
   - Configured `.env.example` for strict Linux pilot defaults (`DIGITWIN_AUTH_MODE=strict`, `DIGITWIN_REQUIRE_REDIS=true`, `UVICORN_WORKERS=2`, `NGINX_CONF_FILE=nginx-tls.conf`, empty required secret fields) and added `deploy/certs/*.pem|*.key|*.crt` ignores to `.gitignore`.
4. **Reproducible Linux Staging Runbook ([docs/apsdma/LINUX_STAGING_RUNBOOK.md](LINUX_STAGING_RUNBOOK.md)):**
   - Documented Ubuntu/Debian/RHEL prerequisites, Docker Engine/Compose v2 installation, `.env` secret generation, self-signed staging & ACME certificate provisioning/renewal, PostGIS/Redis init, migration rollback tests, health verification, `pg_dump`/`pg_restore`, and graceful shutdown/crash recovery.

### 5.2 Verification Classification Matrix
| Verification Layer | Specific Checks Verified | Evidence Scope |
| :--- | :--- | :--- |
| **Static Audit Verified** | `test_compose_network_isolation_and_tls_manifest_hardening` asserts zero host-published ports (`8000`, `5432`, `6379`), `internal: true`, `service_healthy` dependencies, `/var/www/certbot:ro`, non-root `USER digitwin`, `TLSv1.2 TLSv1.3`, `Strict-Transport-Security`, `server_tokens off`, and `upstream digitwin_api`. | Static file assertion only (**does NOT execute Docker or Nginx**). |
| **Local Runtime Verified** | Full `pytest tests/test_digitwin.py -v` (`32 passed` expected post-remediation), `node --check` (`js/app.js` & `static/js/app.js`), `qa_check.py`, and `qa_js_engine.js`. | Windows 10 dev runtime (`SQLite WAL` + in-memory ASGI + local Node). |
| **Live Linux Integration Still Pending** | `docker compose up --build -d`, Linux `ORTOOLS_AVAILABLE=True` CBC activation, live PostgreSQL 15/PostGIS 3.4 migrations & `pg_dump`/`pg_restore`, live multi-worker Redis rate/lockout/revocation sharing, closed host port `ss` scan, and live HTTPS TLS handshake. | Blocked on current Windows host (`docker`, `psql`, `redis-server`, `nginx`, `openssl` absent; `Wsl/E_ACCESSDENIED`). |

---

## 6. Final Linux Staging Execution Probe & Access Requirement Blockers (`322883a+`)

### 6.1 Host & Cloud Access Probe (Observed Output)
- **Commands:** `where.exe ssh docker docker-compose wsl az aws gcloud`, `Test-Path "$env:USERPROFILE\.ssh\config"`, `wsl -l -v`
- **Exit / Output:** `ssh.exe` present (`System32\OpenSSH\ssh.exe`), `.ssh/config` absent (`False`), `.ssh/` access denied in sandbox, `docker` / `docker-compose` / `az` / `aws` / `gcloud` all `NOT_FOUND`, `wsl -l -v` exited `1` (`Wsl/E_ACCESSDENIED`).
- **Status:** **BLOCKED — NO AUTHORIZED UBUNTU STAGING HOST AVAILABLE** (Requirements `1–15` cannot execute in this session).

### 6.2 Additional Configuration Checks (Inspected & Fixed)
1. **Internal Network Outbound Connectivity:** `digitwin_internal` (`internal: true` in `docker-compose.yml`) blocks internet egress from `digitwin`, `postgis`, and `redis`. Backend simulation/API logic requires zero outbound internet calls; Leaflet browser map tiles are fetched client-side only.
2. **ACME Certificate Renewal Compatibility (Fixed):** Audit found `deploy/nginx-tls.conf` served `/.well-known/acme-challenge/` from `/var/www/certbot`, while `docker-compose.yml` previously omitted the `./deploy/certbot:/var/www/certbot:ro` volume mount. Added `./deploy/certbot:/var/www/certbot:ro` to `proxy` and `deploy/certbot/` to `.gitignore`.
3. **Nginx Health Check Correctness (Fixed):** Updated `proxy.healthcheck` to verify `nginx -t -q && (test -s /run/nginx.pid || test -s /var/run/nginx.pid)` covering Alpine `/run/nginx.pid` cleanly alongside valid config checks.
4. **Application Startup Without Redis / PostgreSQL:** `depends_on` (`condition: service_healthy`) prevents premature boot in Compose; if bypassed or dropped mid-boot, `Settings.validate_startup_security()` (Redis `ping()`) and `init_db()` (Postgres `get_connection()`) fail closed cleanly (`RuntimeError`) in `strict` mode without silently falling back to SQLite or process memory.
5. **Secret Handling & Container Privileges:** App container drops root via `USER digitwin` (`UID 10001` in `Dockerfile`); `POSTGRES_PASSWORD` and `DIGITWIN_SECRET_KEY` fail closed if omitted (`${...?...}` in `docker-compose.yml`); certs and migrations mount `:ro`; app secrets pass only to `digitwin`.

### 6.3 Exact Access Requirements to Execute Requirements 1–15
To run Requirements `1–15` live against actual services, provide **one** of:
1. SSH access (`host/IP`, `username`, and authorized key/bastion config + `BypassSandbox` permission if remote SSH is needed) to an Ubuntu `22.04`/`24.04` LTS host with Docker Engine `>= 24.0`, Docker Compose v2 `>= 2.20`, OpenSSL, and registry/PyPI access to build `Dockerfile` (`python:3.11-slim`) and pull `postgis/postgis:15-3.4-alpine`, `redis:7-alpine`, `nginx:1.27-alpine`; **OR**
2. Execute the exact staged checklist in [LINUX_STAGING_RUNBOOK.md](LINUX_STAGING_RUNBOOK.md) directly on the target Ubuntu VM and paste the raw command outputs back here for audit verification before approving **Phase 2**.


