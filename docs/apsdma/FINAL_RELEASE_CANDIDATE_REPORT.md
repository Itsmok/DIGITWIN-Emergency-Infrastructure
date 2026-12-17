# DIGITWIN – Final APSDMA Release-Candidate Assessment Report

**Candidate Branch:** `apsdma-readiness`  
**Audit Baseline Prior to RC Checks:** `2d06964` (`main` untouched at `e9b9836`)  
**Assessment Scope:** Security, simulation math & graph integrity, AP GIS validation, database WAL/backup/PostGIS readiness, hardware-backed performance profiling, and APSDMA institutional documentation.

---

## 1. Executive Release-Candidate Verdict

| Target Usage Tier | Verdict | Justification |
| :--- | :---: | :--- |
| **A. Government Technical Demonstration** | **READY** | Reproducible offline/online dual-mode platform (`26` passing pytest checks after RC hardening, verified desktop & mobile browser QA, zero fabricated real-world claims, persistent `[DEMO]` disclaimers). |
| **B. Controlled Institutional Pilot (Staging Enclave)** | **CONDITIONALLY READY (Subject to Stage B Linux Gate)** | Codebase enforces backend RBAC, trigger-protected append-only audit logging (`SQLite`), login brute-force lockouts, token `jti` revocation, O($N$) GeoJSON/CSV validation, and WAL snapshot backups—**but** Docker image build, Linux OR-Tools `CBC` activation, live PostGIS backend connectivity, and HTTPS/Nginx TLS have **not** been executed on Linux yet. |
| **C. Operational Government Deployment** | **NOT READY** | Requires Phase 2–6 execution: authorized department GIS inventories, historical calibration against documented events, Postgres runtime adapter wiring, Redis-backed multi-worker rate limits, external CERT-In VAPT closure, and formal Government approval. |

---

## 2. Verified Test & Probe Results (Executed on `apsdma-readiness`)

### 2.1 Security & Access Control
- **Strict-Mode Endpoint Sweep (`DIGITWIN_AUTH_MODE=strict`):** Verified `100%` of non-public `/api/v1/*` operational, schema, template, optimizer, simulation, GIS, user-admin, and audit endpoints (`>= 15` checked by `test_strict_mode_all_api_endpoints_enforced`) return HTTP **`401 Unauthorized`** when called anonymously; `/api/v1/auth/demo-token` returns HTTP **`403 Forbidden`**.
- **5-Role RBAC Matrix (`test_rbac_denial_audit_logging_and_all_five_roles`):** Verified least-privilege enforcement across `readonly_analyst`, `response_officer`, `district_operator`, `apsdma_admin`, and `system_admin`, with every `403` denial appending an `RBAC_DENIED` row to `audit_logs`.
- **Tokens, Secret Rotation & Brute-Force Lockout (`test_login_bruteforce_lockout_and_token_revocation`):** Confirmed tampered/expired tokens return `401`, rotating `DIGITWIN_SECRET_KEY` immediately invalidates existing tokens (`401`), `POST /api/v1/auth/logout` persists `jti` revocation cleanly (`401` on replay), and `5` failed logins / `300s` trigger a `60s` HTTP **`429 Retry-After`** lockout.
- **SQLite Audit-Log Append-Only Protection (`test_audit_log_append_only_triggers`):** Verified SQLite triggers (`trg_audit_logs_no_update`, `trg_audit_logs_no_delete`) abort direct `UPDATE` and `DELETE` statements (`sqlite3.DatabaseError`). *(Limitation disclosed honestly: OS administrators with raw disk file access can bypass SQLite triggers; true WORM audit requires external log shipping or hardened Postgres roles.)*
- **CORS, Headers & Encoding:** Verified explicit CORS allowlist (`https://evil.example` denied), security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` on `/auth` & `/audit`), CSV formula prefix escaping, and HTML/JS XSS sanitization.

### 2.2 Simulation, Graph Integrity & Engineering Math
- **Independent Reference Validation:** Hand-calculated `3`-node cascade (`pwr-A -> wtr-B -> med-C`) verified exact agreement at $T+0\text{h}$ (`42.9%`), $T+2\text{h}$ (`17.9%`), and $T+4\text{h}$ (`0.0%`).
- **Seeded Topology Audit:** Both Bhimavaram (`22` nodes / `30` edges) and Palakollu (`10` nodes / `12` edges) confirmed `is_dag=True`, `0` cycles, `0` self-loops, `0` dangling edges, and `0` isolated nodes.
- **Legitimate Feedback Loop Support (`test_legitimate_feedback_cycle_simulation`):** Verified mutual dependencies (`P1 <-> W1 -> M1`) converge cleanly via bounded propagation (`max_iterations = 30`) without being wrongly rejected, while `validate_graph_integrity()` separates multi-node `feedback_cycles` from structural errors (`self_loops`, `dangling_edges`).
- **Deterministic Outputs & Optimizer Bounds:** Identical inputs yield identical outputs; OR-Tools native CBC solver fallback label (`ORTOOLS_AVAILABLE == False`) and resource limits (`allocated <= available`, bridge access precedence, shift window caps) verified cleanly.

### 2.3 GIS Ingestion & Data Integrity
- Confirmed GeoJSON/CSV parsing, strict `EPSG:4326` CRS enforcement (`422` otherwise), Andhra Pradesh extent plausibility warnings, duplicate ID detection (`422`), O($N$) collocated point checks (`2,500` identical points validated in `24.0 ms`), `> 5,000` feature & `> 2 MB` CSV caps (`422`), malformed JSON handling (`422`), provenance tracking, and transactional SQLite rollback on mid-import failure (`test_gis_import_failure_transaction_rollback`).

### 2.4 Hardware-Backed Performance Benchmarks (Local Windows Dev Machine — NOT a Production SLA)
- **Hardware & Software Environment:** `Windows-10-10.0.26300-SP0` (`AMD64`, Intel family 6 model 154, **`16` logical CPU cores**, **`7.68 GB` RAM**), Python `3.11.9`, SQLite `3.45.1` (`WAL` active), `ORTOOLS_AVAILABLE = False` (heuristic optimizer fallback).
- **Methodology:** `3` unmeasured warm-up iterations followed by measured runs on Bhimavaram (`22` nodes, `30` edges):
  - **Pure Engine (30 iterations):** Simulation `p50 = 4.02 ms`, `p95 = 5.95 ms`, `max = 6.58 ms`; Optimizer `p50 = 10.44 ms`, `p95 = 13.06 ms`, `max = 17.48 ms`; process CPU `453.1 ms`; traced peak memory **`0.09 MB`**.
  - **End-to-End FastAPI ASGI (`TestClient`, HTTP + SQLite WAL reads/writes, `3` warm-ups):**
    - `1` worker (`20` pairs = `40` reqs): `20/20 OK`, wall `1581.0 ms`, CPU `1171.9 ms`, mem `0.99 MB`, `sim_http p50 = 37.58 ms (p95 = 47.41 ms)`, `opt_http p50 = 39.65 ms (p95 = 53.64 ms)`.
    - `8` workers (`24` pairs = `48` reqs): `24/24 OK`, wall `1545.1 ms`, CPU `1968.8 ms`, mem `1.72 MB`, `sim_http p50 = 240.93 ms (p95 = 372.35 ms)`, `opt_http p50 = 208.43 ms (p95 = 347.91 ms)`.
    - `16` workers (`32` pairs = `64` reqs): `32/32 OK`, wall `1952.8 ms`, CPU `2375.0 ms`, mem `2.60 MB`, `sim_http p50 = 452.17 ms (p95 = 747.77 ms, max = 871.41 ms)`, `opt_http p50 = 363.88 ms (p95 = 564.81 ms, max = 598.27 ms)`.
- **Observed Bottleneck:** Compute is `< 15 ms`; concurrent HTTP latency scales linearly with worker contention around synchronous SQLite single-writer WAL log commits (`simulation_logs` + `audit_logs`). These local figures are dev diagnostics only and must not be extrapolated into multi-district SLA commitments.

---

## 3. Unverified Requirements & External Dependencies

| Unverified Item | Exact Blocker | Required Action in Stage B Linux Staging |
| :--- | :--- | :--- |
| Docker build & Compose bring-up | No Docker daemon / WSL denied (`Wsl/E_ACCESSDENIED`) on Windows host | Run `docker compose --profile pilot-db --profile pilot-proxy up --build -d` on Linux server |
| Linux OR-Tools CBC activation | Windows Application Control (`[WinError 4551]`) blocks native OR-Tools DLLs | Execute `docker compose exec digitwin python -c "from app.core.optimizer import ORTOOLS_AVAILABLE; assert ORTOOLS_AVAILABLE"` |
| PostGIS migrations & runtime queries | No local PostgreSQL/PostGIS server; `app/database.py` currently queries SQLite directly (`psycopg` repo driver un-wired) | Implement Postgres repository backend in `app/database.py`, run `001_postgis_schema.sql` & `002_rollback.sql`, run `pytest` against PostGIS |
| Nginx HTTPS/TLS & HSTS | No local TLS certificates or Nginx runtime | Configure CA/gov certs inside `deploy/nginx.conf` and verify HTTPS/HSTS headers |
| Shared Redis rate & brute-force store | Single-worker Python dicts split state across `--workers >= 2` | Attach Redis backend when scaling to multiple ASGI workers |
| Live department GIS & event calibration | Synthetic `[DEMO]` data only | Complete Pilot Phase 2 (authorized agency GIS import) & Phase 4 (historical comparison) |

---

## 4. High / Medium Open Risks Summary
1. **Unverified Container / PostGIS / CBC Runtime (`MEDIUM` — External Blocker):** Solved conceptually in configs/migrations, requires Stage B Linux verification before pilot live dry-runs.
2. **Postgres Repository Driver Gap (`MEDIUM`):** `app/migrations/001_postgis_schema.sql` defines PostGIS tables, whereas `app/database.py` executes `sqlite3` SQL (`?` placeholders & WAL pragmas); multi-node Stage C HA needs PostgreSQL adapter wiring + Redis rate store before moving off SQLite.
3. **Host OS File Access on SQLite `audit_logs` (`MEDIUM`):** Triggers protect against SQL `UPDATE`/`DELETE`, not host OS file-level tampering; mitigate via restricted host permissions or external log forwarding.
4. **No External VAPT / Government Certification (`HIGH` for live data):** Commissioning CERT-In empanelled VAPT is mandatory prior to loading real sensitive utility infrastructure coordinates.

---

## 5. Recommended Next Actions
1. **Approve Branch Review:** Inspect `apsdma-readiness` commit history and grant authorization before merging into `main` or pushing.
2. **Provision Stage B Linux VM:** Run the checklist in [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) to verify Docker, PostGIS forward/rollback DDL, and Linux OR-Tools `CBC` activation empirically.
3. **Schedule Pilot Phase 1 Demonstration:** Use [DEMONSTRATION_GUIDE.md](DEMONSTRATION_GUIDE.md) + [APSDMA_PILOT_PROPOSAL.md](APSDMA_PILOT_PROPOSAL.md) to brief APSDMA technical officers and request sanitized West Godavari sample layers for Phase 2 onboarding.
