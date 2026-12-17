# DIGITWIN – APSDMA Controlled Pilot Acceptance Checklist

> **Usage:** Gate checklist governing transition from **Stage A Demonstration** (`df41ce9`) through **Stage B Linux Technical Staging** and **Pilot Phase 6 Go / No-Go Review**. An item cannot be marked **PASS** without recorded command/test evidence on the target environment.

---

## Gate A: Technical Demonstration Readiness (Current Release Candidate `df41ce9`)

| ID | Acceptance Criterion | Measurable Metric / KPI | Target / Pass Condition | Fail Condition | Current RC Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **DEMO-01** | Backend automated verification suite | `pytest tests/test_digitwin.py -v` | `100%` tests passing (`0` failed, `0` skipped) | Any failed or skipped regression test | **PASS (`26/26`, `3.37s`)** |
| **DEMO-02** | Clean-environment reproducible launch | Boot archive from `df41ce9` without pre-seeded DB | `/api/health` HTTP `200`; `22` Bhimavaram & `10` Palakollu assets auto-seeded cleanly | Boot failure or empty asset DB without diagnostic | **PASS (Verified port `8019`)** |
| **DEMO-03** | Zero synthetic/live data ambiguity | UI, API, and exported HTML/CSV inspection | `[DEMO]` asset tags, `Synthetic Demo Data`, and mandatory APSDMA disclaimers present; zero ungrounded live claims | Implies live SCADA/IMD integration or `PRODUCTION VERIFIED` | **PASS (Verified)** |
| **DEMO-04** | Desktop (`1440x900`) & Mobile (`390x844`) browser QA | Console errors, network failures `>= 400`, overflow checks | `0` console errors, `0` uncaught JS exceptions, `0` HTTP `>= 400` in demo flow | Layout overlap, broken handler, or console error | **PASS (Verified)** |

---

## Gate B: Stage B Linux Container, Database & Security Staging Sign-Off

| ID | Acceptance Criterion | Measurable Metric / KPI | Target / Pass Condition | Fail Condition | Stage B Target Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **STG-01** | Container build & multi-service boot | `docker compose --profile pilot-db --profile pilot-proxy up --build -d` | All services report `healthy`/`Up` cleanly without manual patching | Container crash, missing dependency, or failed healthcheck | **UNVERIFIED (Linux Required)** |
| **STG-02** | Linux OR-Tools CBC activation | `/api/health` + `ORTOOLS_AVAILABLE` probe | `"ortools_available": true`; solver runs CBC MIP inside container | Falls back to heuristic inside Linux container | **UNVERIFIED (Linux Required)** |
| **STG-03** | PostGIS forward & rollback DDL + adapter | `001_postgis_schema.sql` & `002_rollback.sql` + Postgres driver | Schema applies cleanly, rolls back cleanly, and `app/database.py` serves assets/GIS features from Postgres | SQL errors, failed rollback, or SQLite-only lock-in | **UNVERIFIED (Postgres & Driver Wiring Pending)** |
| **STG-04** | Strict authentication & 5-role RBAC | `DIGITWIN_AUTH_MODE=strict` route sweep | `100%` protected endpoints return `401` anonymously; `demo-token` returns `403`; `readonly_analyst` mutations blocked (`403`) + logged | Any unauthenticated mutation or admin read allowed | **PASS (Automated Tested in Memory; Retest on Linux Container)** |
| **STG-05** | Transport security & rate limiting | HTTPS reverse proxy check + worker lockout test | TLS 1.3 + HSTS active on external URL; `5` failed logins lock out across all configured ASGI workers (Redis store if `workers >= 2`) | Plain HTTP exposed publicly or split lockout state across workers | **UNVERIFIED (Nginx/TLS & Redis Pending)** |
| **STG-06** | Backup & restore drill | `pg_dump` / `scripts/backup_db.py` clean restore | Restored DB preserves 100% asset, GIS dataset, and `audit_logs` row counts and passes healthcheck | Corrupted snapshot or missing tables after restore | **SQLite PASS / PostGIS UNVERIFIED** |

---

## Gate C: Pilot Phase 2–5 Operational Evaluation Criteria (Participating Agencies)

| ID | Pilot Dimension | Measurable KPI | Pass Threshold (Subject to Pilot Charter) | Fail / Escalation Trigger |
| :--- | :--- | :--- | :--- | :--- |
| **PLT-01** | Authorized GIS Onboarding (Phase 2) | Validation pass rate via `/api/v1/gis/validate` | `100%` of submitted pilot layers conform to `EPSG:4326`, non-null coordinates, unique IDs, and recorded department provenance | Unvalidated or missing-CRS inventories loaded manually bypassing validator |
| **PLT-02** | Graph & Dependency Integrity (Phase 2) | `GET /api/v1/simulation/validate-topology` diagnostics | `0` `self_loops`, `0` `dangling_edges`, and `0` unintended isolated facilities in pilot network | Broken feeder/access edges distorting cascade paths |
| **PLT-03** | Historical Tabletop Calibration (Phase 4) | Domain engineering review across `>= 1` past cyclone/flood event | Utility, Water, Medical, Telecom, and R&B engineers sign off on qualitative cascade sequence and document calibrated `backup_cap_hours` & repair estimates | Critical dependencies missed or model output contradicts physical system behavior without documented fix |
| **PLT-04** | DEOC Operator Workflow Speed (Phase 5) | End-to-end tabletop drill completion time (`scenario -> fault -> optimizer -> CSV/PDF export`) | Trained DEOC operators complete full drill workflow within `<= 15 minutes` without developer assistance | UI confusion, ambiguous labels, or inability to adjust constrained fleet resources |
| **PLT-05** | Concurrency & API Responsiveness (Phase 5) | End-to-end simulation & optimization latency under staged DEOC pilot load (target concurrent pilot users, e.g., `10–25`) | Zero HTTP `5xx` errors under concurrent pilot load; `p95` response latency stays within mutually agreed pilot target (`<= 1.0s` recommended baseline) | Database lock errors, HTTP `5xx`, or unbounded memory growth |
| **PLT-06** | Independent Security Closure (Phase 5) | External / CERT-In empanelled VAPT report | `0` unresolved `CRITICAL` and `0` unresolved `HIGH` findings prior to hosting live/restricted official utility coordinates | Unremediated `CRITICAL`/`HIGH` vulnerability |

---

## Final Pilot Go / No-Go Sign-Off Block

- [ ] **Gate A Verified** (Technical Demonstration Baseline Preserved)
- [ ] **Gate B Verified** (Stage B Linux Container, OR-Tools CBC, PostGIS, TLS & Backup Restore Passed)
- [ ] **Gate C Verified** (Agency GIS Onboarded, Phase 4 Calibration Signed Off, Phase 5 DEOC Drill & VAPT Closed)

**Recommendation Outcome:** `[ ] APPROVE CONTROLLED EXPANSION` | `[ ] EXTEND PILOT / REMEDIATE` | `[ ] DO NOT ADVANCE`
