# DIGITWIN – Final Independent Adversarial Technical Audit Report

**Audit Target:** `DIGITWIN-Emergency-Infrastructure` (Branch: `apsdma-readiness`, Initial Audit Baseline: `7a14acc`)  
**Evaluation Role:** Independent Government Technical Evaluation Team  
**Audit Method:** Direct code inspection, independent mathematical verification, adversarial HTTP/RBAC/GIS probes (`TestClient`), SQLite WAL backup/restore drills, multi-worker CPU/RAM profiling, and documentation cross-checking.

---

## Executive Verdict of Audit Findings

| Severity | Found During Audit | Fixed & Retested in Codebase | Remaining Open / External Blockers |
| :--- | :---: | :---: | :---: |
| **CRITICAL** | 0 | 0 | 0 |
| **HIGH** | 2 | 2 | 0 |
| **MEDIUM** | 5 | 3 | 2 *(operational/external infra)* |
| **LOW** | 2 | 1 | 1 *(documented performance optimization)* |

---

## Detailed Severity-Classified Findings

### [HIGH-01] O(N²) Spatial Scan & Warning-Explosion DoS on Collocated GIS Uploads
- **Severity:** **HIGH**
- **Evidence:** Initial adversarial probe submitting `2,500` GeoJSON `Point` features (`POST /api/v1/gis/validate`) sharing coordinates `[81.5, 16.5]` consumed **`6,892.6 ms`** (`~6.9s` CPU block) because `validate_geojson_payload()` iterated over all previously seen points (and even an un-capped spatial bucket would emit `3.12 million` pairwise warning strings when collocated). Uncapped feature arrays also lacked upper bounds.
- **Reproduction Procedure:** `POST /api/v1/gis/validate` with a `FeatureCollection` of `2,500` identical `[81.5, 16.5]` points.
- **Impact:** An authenticated operator (or bug in departmental GIS export) could stall single-process ASGI workers and exhaust worker memory.
- **Recommended Remediation:** Replace pairwise list scan with an O($N$) spatial grid bucket (`1e-4°`) capping stored bucket samples at `2`, capping proximity warnings at `50`, enforcing `MAX_GIS_FEATURES = 5000` and `MAX_CSV_BYTES = 2_000_000`, and rejecting `NaN`/`Inf` floats.
- **Status:** **FIXED & RETESTED.** Verified in `app/core/gis_ingestion.py`, `app/routers/gis.py`, `test_gis_oversized_cap_and_fast_spatial_validation` (`2,500` collocated points retested cleanly in **`24.0 ms`**; `5,001` features rejected with HTTP `422`).

---

### [HIGH-02] Missing Per-Account / IP Brute-Force Throttling on `/api/v1/auth/login`
- **Severity:** **HIGH**
- **Evidence:** Adversarial login probe (`15` rapid failed password guesses against `audit_sysadmin`) returned HTTP `401` on all `15` attempts without lockout or exponential cooldown (`15 rapid bad logins statuses: {401}`), protected only by the global `240` rpm API limit.
- **Reproduction Procedure:** Send `5+` consecutive `POST /api/v1/auth/login` requests with invalid passwords for a valid username from `testclient`.
- **Impact:** High-rate password guessing possible against government operator accounts under `DIGITWIN_AUTH_MODE=strict`.
- **Recommended Remediation:** Enforce per-username + client-IP sliding-window brute-force throttle locking repeated failures cleanly with HTTP `429 Retry-After` and recording `LOGIN_THROTTLED` audit events.
- **Status:** **FIXED & RETESTED.** Implemented `LoginAttemptTracker` (`5` failures in `300s` -> `60s` lockout) in `app/core/security.py` and `app/routers/auth.py`; verified `{401, 429}` lockout behavior and audit logging in `test_login_bruteforce_lockout_and_token_revocation`.

---

### [MEDIUM-01] Absent Token Revocation / Replay Control for Active Signed Bearer Tokens
- **Severity:** **MEDIUM**
- **Evidence:** Prior to remediation, `GET /api/v1/audit/logs` replayed a valid `apsdma_admin` Bearer token identically across repeated calls with no `/auth/logout` endpoint or `jti` revocation denylist (`exp = 480 min`). Secret rotation (`settings.SECRET_KEY` change) did immediately invalidate tokens (`401`).
- **Reproduction Procedure:** Issue Bearer token, call protected route, attempt logout/revocation, replay same token.
- **Impact:** A compromised token could not be revoked prior to natural expiry (`8` hours) without restarting with a rotated signing secret (logging out all users globally).
- **Recommended Remediation:** Persist revoked token `jti` identifiers cleanly in `revoked_tokens` table, check inside `decode_access_token()`, and expose `POST /api/v1/auth/logout`.
- **Status:** **FIXED & RETESTED.** Implemented `db_revoke_token()` / `db_is_token_revoked()` + `/api/v1/auth/logout`; verified immediate HTTP `401` on post-logout token replay in `test_login_bruteforce_lockout_and_token_revocation`.

---

### [MEDIUM-02] RBAC 403 Denials Missing From Persistent Audit Trail
- **Severity:** **MEDIUM**
- **Evidence:** Initial security matrix verified all 5 RBAC roles enforced cleanly (`readonly_analyst` blocked `403` on `/fault`, `/repair`, `/gis/import/*`, `/audit/logs`, `/auth/users`; `apsdma_admin` blocked `403` on `POST /auth/users`), **but** inspecting `audit_logs` showed only `LOGIN` denials were persisted; `403` role rejections inside `require_roles()` produced no `audit_logs` record (`Recent DENIED audit entries: ['LOGIN', ...]`).
- **Reproduction Procedure:** Send `GET /api/v1/auth/users` using a `readonly_analyst` token, then query `GET /api/v1/audit/logs` as `system_admin`.
- **Impact:** Incomplete forensic audit visibility during unauthorized privilege-escalation probing.
- **Recommended Remediation:** Log `RBAC_DENIED` (`outcome="DENIED"`) inside `require_roles()` prior to raising `403`.
- **Status:** **FIXED & RETESTED.** Verified `RBAC_DENIED` audit rows recorded accurately across all rejected endpoints (`test_rbac_denial_audit_logging_and_all_five_roles`).

---

### [MEDIUM-03] Dangling Graph Edge References Silently Dropped Without Validation Visibility
- **Severity:** **MEDIUM**
- **Evidence:** Feeding `pwr-A -> missing-node` alongside self-loop `pwr-A -> pwr-A` into `CascadeSimulationEngine` cleanly caught the self-loop in `validate_graph_integrity()`, **but** silently discarded `pwr-A -> missing-node` inside `_build_graph()` with zero diagnostic visibility.
- **Reproduction Procedure:** Instantiate `CascadeSimulationEngine` with an edge referencing an unknown target ID and call `validate_graph_integrity()`.
- **Impact:** Corrupt topology imports with mismatched asset IDs could silently omit critical dependencies without warning engineers.
- **Recommended Remediation:** Record missing-endpoint edges in `self.dangling_edges` and expose `dangling_edge_count`, `dangling_edges`, and `feedback_cycles` (separate from `self_loops`) in `validate_graph_integrity()`.
- **Status:** **FIXED & RETESTED.** Implemented in `app/core/graph_engine.py` and verified by `test_dangling_edge_and_self_loop_diagnostics`. *(Note: Bhimavaram and Palakollu seeded datasets remain clean DAGs with `0` cycles, `0` self-loops, `0` dangling edges, and `0` isolated nodes.)*

---

### [MEDIUM-04] Docker Container Build, PostGIS Execution & Linux OR-Tools CBC Solver Unverified at Runtime
- **Severity:** **MEDIUM (External Host Blocker)**
- **Evidence:** `docker` CLI, PostgreSQL (`psql`), and WSL (`Wsl/E_ACCESSDENIED`) are unavailable on this Windows host. Moreover, Windows Application Control blocks native binaries inside `ortools` (`[WinError 4551]`) and SQLAlchemy Cython extensions.
- **Impact:** `Dockerfile`, `docker-compose.yml`, Nginx proxy config, `001_postgis_schema.sql`, and Linux OR-Tools `CBC` activation (`ORTOOLS_AVAILABLE=True`) are inspected cleanly in source code **only** and not runtime-verified on Linux/PostgreSQL.
- **Recommended Remediation:** Execute Stage B container smoke build (`docker compose --profile pilot-db --profile pilot-proxy up --build`) and run `pytest tests/test_digitwin.py` inside Linux Docker during Pilot Phase 3 setup before onboarding authorized district data.
- **Status:** **OPEN / BLOCKED BY EXTERNAL DEPENDENCY.** Explicitly disclosed in `DEPLOYMENT_GUIDE.md` & `TESTING_AND_VALIDATION.md`.

---

### [MEDIUM-05] In-Memory Rate Limiters & Unterminated TLS / Missing External VAPT
- **Severity:** **MEDIUM (Operational Readiness Gap)**
- **Evidence:** `RateLimitMiddleware` and `LoginAttemptTracker` keep sliding-window dictionaries in single-worker process memory (`uvicorn --workers 2` splits rate budgets across workers), and Uvicorn serves HTTP cleanly without native TLS termination or CERT-In VAPT sign-off.
- **Impact:** Acceptable for Stage A/B single-instance evaluation; insufficient for multi-replica HA Stage C government production.
- **Recommended Remediation:** Terminate TLS 1.3 via reverse proxy (`deploy/nginx.conf`), wire shared Redis store for multi-worker rate/lockout tracking, and schedule independent CERT-In VAPT before Stage C rollout.
- **Status:** **OPEN / DOCUMENTED FOR STAGE C PILOT.**

---

### [LOW-01] Multi-Worker HTTP Latency Bottleneck From Synchronous SQLite Write Logging
- **Severity:** **LOW**
- **Evidence:** While pure compute scales fast (`22` nodes: `sim=10.45–13.51 ms`, `opt=17.25–22.57 ms`, `500` nodes: `sim=104.73–153.79 ms`), 16-worker concurrent load (`64` HTTP POSTs) measured `wall=1808.5 ms`, process CPU `2328.1 ms`, peak traced memory `3.03 MB`, and `Sim HTTP p50=407.81 ms` (`Opt p50=410.22 ms`), because each request triggers synchronous SQLite WAL write commits (`simulation_logs` + `audit_logs`) serialized behind SQLite's single-writer lock. Removing per-connection `PRAGMA journal_mode=WAL` overhead improved `wall` from `2582.5 ms` -> `1808.5 ms`, while synchronous log commits remain the primary HTTP tail factor under heavy concurrent load.
- **Impact:** Cleanly handles small evaluation groups (`32/32` pairs OK, `0` database lock errors); for state-wide multi-district load (`> 50` concurrent users), asynchronous background log batching + PostgreSQL/PostGIS MVCC concurrency is recommended.
- **Status:** **OPTIMIZED & DOCUMENTED.**

---

### [LOW-02] Documentation Benchmark Numbers Lagged Latest Re-Run Prior to Audit Sync
- **Severity:** **LOW**
- **Evidence:** `TESTING_AND_VALIDATION.md` cited earlier single-run benchmark timings (`7.24 ms`) prior to adding the `24.0 ms` GIS spatial check and 16-worker CPU/RAM profiling. All claims of government endorsement/approvals were audited across `docs/apsdma/*.md` and confirmed clean (explicit disclaimers present).
- **Status:** **FIXED & VERIFIED.** Synchronized `docs/apsdma/SECURITY_ASSESSMENT.md` and `docs/apsdma/TESTING_AND_VALIDATION.md` with exact post-fix metrics and remediation state.

---

## Independent Verification Summary Across All 6 Priorities

| Priority Area | Key Verification Run | Final Verified Outcome |
| :--- | :--- | :--- |
| **1. Security & RBAC** | 5-role sensitivity matrix, expired/tampered/revoked tokens, secret rotation, `429` brute-force lockout, strict mode `401`, CORS bad-origin reject, security headers, `RBAC_DENIED` audit logs | **PASS** (all checks green; TLS/Redis noted open for Stage C) |
| **2. Simulation Correctness** | Hand-calculated T0 (`42.9%`), T2 (`17.9%`), T4 (`0.0%`), DAG invariant (`0` cycles/`0` isolated), self-loop/dangling detection, Flood/Cyclone/Grid edge cases, determinism, optimizer bounds | **PASS** |
| **3. GIS Ingestion** | Bad CRS (`422`), duplicate ID (`422`), OOB coords, CSV/GeoJSON templates, `2,500` collocated points (`24.0 ms`), `>5,000` cap (`422`), SQLite mid-import rollback test | **PASS** |
| **4. DB & Deployment** | SQLite `WAL` active (`wal`), WAL backup + restore asset count roundtrip (`32`), PostGIS DDL syntax reviewed; **Docker build & Linux CBC unverified on Windows host** | **PASS (SQLite) / BLOCKED (Docker/Linux)** |
| **5. Performance** | 22/100/500 node scaling + 12-worker (`372.9 ms`) & 16-worker profiled runs (`wall=1808.5 ms`, `cpu=2328.1 ms`, `mem=3.03 MB`) | **PASS (Bottleneck identified)** |
| **6. Automated Regression** | `pytest tests/test_digitwin.py -v` after all adversarial fixes | **23/23 PASSED (`3.10s`)** |
