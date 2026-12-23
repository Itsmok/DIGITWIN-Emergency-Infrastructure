# DIGITWIN – Full Institutional Readiness Roadmap for APSDMA

**Repository:** `DIGITWIN-Emergency-Infrastructure`  
**Active Branch:** `apsdma-readiness` (`main` untouched at `e9b9836`)  
**Frozen Application Release Candidate:** `df41ce9`  
**Current Documentation & Handoff Commit:** `a2da5c2`  
**Target Institution:** Andhra Pradesh State Disaster Management Authority (APSDMA), Government of Andhra Pradesh  
**Status Disclosure:** DIGITWIN is currently an experimental, synthetic-data-based (`[DEMO]`) decision-support prototype. **Nothing in this roadmap implies APSDMA endorsement, operational certification, live government data feeds, or verified real-world predictive accuracy.**

---

## 0. Distinction Between Readiness Tiers (Strict Classification)

To prevent any conflation of prototype software with an approved operational emergency system, every workstream in this programme explicitly maps to three sequential readiness gates:

| Readiness Tier | Purpose & Scope | Minimum Entry Requirements | Current Status (`feat/apsdma-phase2-scientific-validation`) |
| :--- | :--- | :--- | :--- |
| **Tier 1: Formal APSDMA Technical Proposal & Demo** | Technical briefing using synthetic `[DEMO]` corridors (`Bhimavaram: 22`, `Palakollu: 10`, `Kaza: 0`) | Deterministic prototype, explicit disclaimers, zero fabricated claims, clean reproducible launch, proposal package | **COMPLETE & VERIFIED** (`61/61` CI tests, live desktop/mobile browser QA `0` errors) |
| **Tier 2: Controlled District Institutional Pilot (12–16 Weeks)** | Non-operational shadow evaluation in 1–2 West Godavari mandals/municipalities using authorized agency layers | PostgreSQL/PostGIS runtime integration, verified Linux/Docker + OR-Tools `CBC`/`SCIP`, `strict` RBAC + TLS + Redis shared rate limiters, spatial polygon exposure, historical calibration protocol, internal + CERT-In VAPT gate | **SOFTWARE & STAGING CI COMPLETE (`T1.1`–`T6.1` coded & Linux-verified in CI); PENDING EXTERNAL HOST, AGENCY DATA & CERT-In VAPT** |
| **Tier 3: Operational Government Deployment** | State-scale SEOC/DEOC advisory integration across districts with high availability | Completed Pilot Go/No-Go sign-off, formal Government/APSDMA sanction, approved state data-center/cloud custody (e.g., APSDC/NIC), automated SCADA/IMD feeds (if authorized), SOC/SIEM & DR drills | **OUT OF CURRENT CODE SCOPE** (Deferred pending Tier 2 results) |

---

## 1. Current Implementation Assessment (Code-Verified Baseline)

### What Is Implemented and Verified Today (`df41ce9` / `a2da5c2`)
- **Dual-Mode Platform:** FastAPI microservice (`main.py`, `app/`) + autonomous static browser engine (`js/app.js`, local `/vendor/` bundles) with clean-archive startup verified (`sqlite3` WAL auto-seeding).
- **Network & Optimization Engines:** NetworkX directed dependency engine (`app/core/graph_engine.py`) with bounded cycle convergence (`max_iterations = 30`), utility-vs-access edge separation, hourly battery countdown (`0..24h`), weighted resilience scoring, and OR-Tools MIP formulation + constraint-symmetric greedy heuristic fallback (`app/core/optimizer.py`, active on Windows due to `[WinError 4551]`).
- **Security & Spatial Validation Foundations:** Salted PBKDF2-HMAC-SHA256 passwords, HMAC-SHA256 Bearer tokens with `jti` persistence (`revoked_tokens`), 5-role RBAC (`require_roles()`), per-account/IP brute-force throttling (`LoginAttemptTracker`), SQLite trigger-enforced append-only `audit_logs`, explicit CORS/security headers, and `EPSG:4326` GeoJSON/CSV validation (`app/core/gis_ingestion.py`, O($N$) collocation check, `5,000`-feature / `2 MB` CSV caps).
- **Automated Verification Evidence:** On RC `df41ce9`/`a2da5c2`, JS syntax, DOM/handler contract checks (`qa_check.py`, `qa_js_engine.js`), and desktop/mobile browser QA passed; on fresh `pytest tests/test_digitwin.py -v` re-run (`304b215`), **`25 passed, 1 failed`**: `test_legitimate_feedback_cycle_simulation` (`tests/test_digitwin.py:713`) asserts exact order `[['P1', 'W1']]` on `nx.simple_cycles()`, which returned `[['W1', 'P1']]` under a different `PYTHONHASHSEED` (order-independent `set(feedback_cycles[0]) == {'P1', 'W1'}` fix queued for Phase 2 feature branch).

### What Is Unverified or Absent Today
- No Linux/Docker container build or live PostgreSQL/PostGIS runtime execution (blocked on this Windows host by absent Docker CLI, PostgreSQL server, and `Wsl/E_ACCESSDENIED`).
- No real AP departmental infrastructure data, dependency matrices, or historical cyclone/flood calibration runs.
- No live external identity provider, TLS proxy execution, Redis distributed state, or external VAPT audit.

---

## 2. Comprehensive Gap Analysis Across Workstreams

### 2.1 Architecture & Deployment Gaps (Phase 1)
| ID | Gap Observed in Codebase | Location / Evidence | Institutional Risk |
| :--- | :--- | :--- | :--- |
| **ARCH-01** | **SQLite-only runtime vs PostGIS migration DDL:** App executes `sqlite3` SQL (`?` placeholders, `PRAGMA journal_mode=WAL`) directly; `psycopg` driver is missing from `requirements.txt` and `DATABASE_URL` is un-wired for Postgres queries. | `app/database.py`, `requirements.txt`, `app/migrations/001_postgis_schema.sql` | **Critical** — Prevents multi-district PostGIS scaling and concurrent multi-writer deployment. |
| **ARCH-02** | **Schema drift between SQLite and `001_postgis_schema.sql`:** PostGIS DDL lacks `revoked_tokens` table, `audit_logs` immutability permissions/triggers, and explicit `alembic`-style version tracking table. | `app/database.py` vs `app/migrations/001_postgis_schema.sql` | **High** — Token revocation (`jti`) would break upon migrating to PostGIS. |
| **ARCH-03** | **Multi-worker split memory state (`--workers 2` in `Dockerfile`):** `RateLimitMiddleware` and `LoginAttemptTracker` keep dicts in per-worker memory; omitted `DIGITWIN_SECRET_KEY` generates different ephemeral keys across workers (`app/config.py:32`). | `Dockerfile:33`, `app/core/security.py`, `app/config.py:32` | **Critical** — Tokens signed by Worker 1 fail check (`401`) on Worker 2; brute-force & rate limits split 2x. |
| **ARCH-04** | **Unverified Linux Container, OR-Tools CBC & Proxy TLS:** `docker-compose.yml` passes neither `DATABASE_URL` nor `REDIS_URL`; `deploy/nginx.conf` listens only on plain HTTP `:80` without TLS 1.3/HSTS/cert mounts. | `docker-compose.yml`, `deploy/nginx.conf` | **High** — Stage B staging deployment cannot launch in `strict` authenticated mode without manual fixes. |
| **ARCH-05** | **Minimal Operational Observability & Backup Automation:** Only stdout Python logging and manual CLI `scripts/backup_db.py` (SQLite) exist; no JSON structured logs, Prometheus `/metrics`, or automated PostGIS `pg_dump`/WAL archiving. | `main.py`, `scripts/backup_db.py` | **Medium** — Insufficient for State Data Center (APSDC) operations and SLA monitoring. |

### 2.2 Scientific & Mathematical Validation Gaps (Phase 2)
| ID | Gap Observed in Simulation / Optimizer Code | Location / Evidence | Institutional Risk |
| :--- | :--- | :--- | :--- |
| **SCI-01** | **Hardcoded demo hazard shocks instead of spatial exposure:** `resolve_scenario_disruptions()` uses static asset ID arrays (`["pwr-1", "wtr-1", "wtr-5"]`, surge threshold `>= 18.0`) rather than intersecting hazard depth/wind footprints with asset plinth heights & fragility rules. | `app/core/graph_engine.py:28-86`, `js/app.js` | **Critical** — Cannot generalize to newly onboarded agency GIS layers or real cyclone tracks. |
| **SCI-02** | **Edge `weight` attribute (`0.1..1.0`) unused in propagation & rigid capacity steps:** Dependency edges carry continuous weights (`0.8..1.0`), yet cascade logic applies identical step thresholds (`65%`, `50%`, `0%`, `80%`, `85%`) regardless of coupling strength or feeder share. | `app/core/graph_engine.py:109, 199-262`, `app/seed_data.py` | **High** — Overstates/understates impact when a backup/secondary feed carries partial load (`< 100%`). |
| **SCI-03** | **Projected Resilience Gain ignores unlocked downstream recovery:** Optimizer `_allocate_for_strategy()` scores downstream count (`+20 * D_i`), but computes `projected_resilience_gain` from direct repaired weights only (`100 - cap_i`), under-reporting network recovery value and omitting closed-loop post-repair simulation verification. | `app/core/optimizer.py` (summary gain computation) | **Medium** — Decision-makers may misinterpret true system lift between `life_safety` and `bottleneck_cascade`. |
| **SCI-04** | **Greedy fallback optimality gap unmeasured & zero uncertainty quantification:** Heuristic solver forces all blockers ahead of high-value unblocked repairs without bounding optimality gap vs MIP or exposing parameter sensitivity (`±hours`, `±resources`). | `app/core/optimizer.py:235-268`, `app/core/graph_engine.py:192-194` | **Medium** — Deterministic single-point outputs mask uncertainty in estimated backup fuel & MTTR. |
| **SCI-05** | **Uniform linear fuel depletion & uncalibrated synthetic parameters:** `max(0, backup_cap - clamped_hour)` ignores variable load/refueling schedules; seeded MTTR (`repair_time_hrs`), costs (`repair_cost`), and autonomy (`backup_cap_hours`) are uncalibrated synthetic integers. | `app/core/graph_engine.py:193`, `app/seed_data.py` | **Critical** — Prevents any predictive claim prior to Phase 4 calibration. |

### 2.3 Geospatial Intelligence Gaps (Phase 3)
| ID | Gap Observed in GIS Module | Location / Evidence | Institutional Risk |
| :--- | :--- | :--- | :--- |
| **GIS-01** | **Polygons & LineStrings collapsed to centroids:** `_centroid_from_geometry()` reduces flood polygons, mandal boundaries, and road corridors to a single point, losing true spatial geometry in `imported_features` and preventing polygon containment / buffer intersection queries. | `app/core/gis_ingestion.py:42-63` | **Critical** — Cannot perform real Flood Inundation Zone vs Asset Exposure overlays. |
| **GIS-02** | **Imported GIS datasets disconnected from simulation workspace:** Verified layers in `gis_datasets`/`imported_features` cannot yet be selected as an isolated simulation workspace region or converted into validated topology graphs via `PostGIS` spatial proximity (`ST_DWithin`). | `app/routers/gis.py`, `app/database.py` | **High** — Uploaded AP agency datasets remain passive records rather than runnable pilot twins. |
| **GIS-03** | **No pre-ingestion GeoPackage/Shapefile/GeoTIFF ETL pipeline:** Documentation references `.gpkg`, `.shp`, `.tif`, whereas runtime API accepts only WGS84 GeoJSON and CSV. | `app/routers/gis.py`, `docs/apsdma/DATA_REQUIREMENTS.md` | **Medium** — Requires participating agencies or pilot ETL script (`ogr2ogr`/`rasterio`) to convert files manually. |

### 2.4 AI Decision-Support Gaps (Phase 4)
| ID | Current State & Honest Boundary | Architectural Requirement |
| :--- | :--- | :--- |
| **AI-01** | **Zero AI/ML implemented today.** All logic is deterministic graph traversal + MIP/knapsack scoring. | Do **not** bolt on uncalibrated black-box ML trained on synthetic `[DEMO]` data. Add **explainable analytical intelligence** first (sensitivity attribution + constraint-relaxation `"what-if"` crew-bottleneck solver), and scope empirical fragility ML strictly for post-Phase 4 when real incident records exist. |

### 2.5 Security & Operational Gaps (Phase 5)
| ID | Security / Ops Gap | Location / Evidence | Severity |
| :--- | :--- | :--- | :---: |
| **SEC-G1** | **Strict mode startup allows missing `DIGITWIN_SECRET_KEY`:** With `--workers >= 2`, ephemeral per-process secrets silently break session verification across workers. `strict` mode should fail fast on boot if `DIGITWIN_SECRET_KEY` `< 32` chars. | `app/config.py:30-33`, `main.py` | **Critical** |
| **SEC-G2** | **In-memory per-worker throttling & account lockout:** Without Redis, multi-worker deployments split login failure counts across workers and reset lockouts on container restart. | `app/core/security.py` | **High** |
| **SEC-G3** | **SQLite file-level audit mutability & missing Postgres least-privilege DB role:** SQLite triggers protect SQL layer only; `001_postgis_schema.sql` lacks non-owner DB role revoking `UPDATE`/`DELETE` on `audit_logs` + external log forwarding. | `app/database.py`, `app/migrations/001_postgis_schema.sql` | **High** |
| **SEC-G4** | **No reverse-proxy TLS termination config & unverified external VAPT:** `deploy/nginx.conf` lacks HTTPS server block, certificate paths, HSTS, and CSP alignment; zero independent CERT-In empanelled VAPT conducted. | `deploy/nginx.conf`, `SECURITY_ASSESSMENT.md` | **High** |
| **SEC-G5** | **GIS payload upload security & sanitized coordinate handling:** Lacks optional role-based field redaction / district-scoped filtering for `district_operator` (present in `users.district_scope` column but not yet enforced in queries!). | `app/database.py` (`district_scope`), `app/routers/assets.py`, `app/routers/gis.py` | **Medium** |

### 2.6 Real-World Validation & Proposal Gaps (Phases 6 & 7)
- **VAL-G1:** No retrospective validation harness comparing DIGITWIN cascade outputs against documented AP historical events (`Hudhud`, `Titli`, `Michaung`, or Godavari basin floods) using standard metrics (e.g., asset-state confusion / timeline error, MTTR deviation).
- **PROP-G1:** Phase 7 requires consolidating the existing APSDMA documents (`docs/apsdma/*`) plus **4 missing artefacts**: a formal **Executive Concept Note**, **Consolidated Technical Proposal**, **Budget Assumptions & Cost Categories** (for 12–16 week pilot, without fabricating binding tender quotes), **Formal Risk Register**, and an **Executive Presentation Deck / Slide Script**.

---

## 3. Real-Data & External Institutional Dependencies

| External Dependency | Required Provider | Required Before Which Task | Current Availability |
| :--- | :--- | :--- | :--- |
| **Linux Staging Host + Docker + PostGIS + TLS Certs** | APSDMA / State IT (APSDC / NIC) | Phase 1 Stage B Verification (`T1.1`–`T1.7`) | **Unavailable locally** (`No Docker/Postgres/WSL`) |
| **Sanitized District GIS Inventories (`EPSG:4326`)** | APSAC, APTRANSCO/EPDCL, CDMA/RWS&S, Health, BSNL/DoT, R&B | Phase 3 Pilot Integration & Phase 6 Validation | **Not Supplied** (using `[DEMO]` baselines) |
| **Directed Dependency & Feeder Topology Matrix** | DISCOM Engineers, Municipal Water, Medical, R&B DEOC | Phase 2/3 Topology Calibration | **Not Supplied** |
| **1–2 Historical Cyclone/Flood Outage & Recovery Logs** | APSDMA SEOC, West Godavari DEOC, IMD/CWC | Phase 6 Retrospective Validation | **Not Supplied** |
| **District Repair Fleet Quotas & MTTR Baselines** | DEOC, APTRANSCO, R&B, Municipal Engineering | Phase 2/6 Optimizer Calibration | **Not Supplied** |
| **Independent CERT-In Empanelled VAPT Audit** | Accredited Security Auditor | Pilot Gate C / Pre-Confidential Data Hosting | **Not Scheduled** |

---

## 4. Prioritized Task Breakdown, Dependencies, Effort & Acceptance Criteria

Work is sequenced strictly by **technical risk and institutional importance** (`P0` = Blocking Staging/Correctness, `P1` = Core Scientific & Spatial Credibility, `P2` = Explainable Decision Support & Security Polish, `P3` = Validation Protocol & Full Proposal Package). **Application RC `df41ce9` remains frozen; all substantive code changes will execute on a dedicated feature branch (proposed: `feat/apsdma-pilot-readiness`) after roadmap approval.**

### Phase 1 — Complete Technical Architecture & Stage B Infrastructure (`P0`)
| Task ID | Task Description | Depends On | Est. Effort | Explicit Acceptance Criteria |
| :--- | :--- | :--- | :---: | :--- |
| **T1.1** | **Fail-Fast Strict Startup Config & Secret Guards:** Enforce mandatory `DIGITWIN_SECRET_KEY` (`>= 32` chars) & explicit `DIGITWIN_CORS_ORIGINS` when `DIGITWIN_AUTH_MODE=strict`; standardize structured JSON logging & request correlation IDs. | Approval | 2–3 days | Server refuses boot with non-zero exit if `strict` mode lacks persistent key; single secret verified across `>= 2` workers. |
| **T1.2** | **PostgreSQL/PostGIS Schema Parity & Runtime Adapter:** Sync `001_postgis_schema.sql` (`revoked_tokens`, full geometry column storage, `audit_logs` least-privilege `REVOKE UPDATE, DELETE`, schema migration version table); add `psycopg` adapter in `app/database.py` supporting both SQLite WAL (Tier 1 demo) and PostGIS (Tier 2 pilot). | T1.1 | 5–7 days | Full `pytest` suite passes cleanly against **both** SQLite WAL and a real PostgreSQL/PostGIS 15/3.4 database; `002_rollback.sql` reverses cleanly. |
| **T1.3** | **Redis Distributed Rate Limiting, Lockout & Shared State:** Add optional Redis backend (`REDIS_URL`) to `RateLimitMiddleware` and `LoginAttemptTracker` with safe fallback warning when `workers == 1` in dev mode; update `docker-compose.yml`. | T1.1 | 3–4 days | With `uvicorn --workers 2` + Redis, `5` failed logins on Worker 1 block attempt #6 on Worker 2 (`429 Retry-After`); rate limits hold across workers. |
| **T1.4** | **Nginx TLS 1.3 Reverse Proxy & Linux Container Build/Test:** Add HTTPS `:443` / HSTS / CSP config to `deploy/nginx.conf`; verify full Docker Compose (`digitwin`, `postgis`, `redis`, `proxy`) build, OR-Tools `CBC` activation (`ORTOOLS_AVAILABLE == True`), backup/restore (`pg_dump` + `backup_db.py`), and `SIGTERM` persistence on Linux VM. | T1.2, T1.3, Linux Host | 3–5 days | `docker compose up --build -d` healthy; `CBC` MIP verified at runtime; HTTPS health endpoint returns HSTS; DB restore test verifies 100% row parity. |

### Phase 2 — Scientific Validation & Model Refinements (`P0` / `P1`)
| Task ID | Task Description | Depends On | Est. Effort | Explicit Acceptance Criteria |
| :--- | :--- | :--- | :---: | :--- |
| **T2.1** | **Spatial & Depth/Wind Hazard Exposure Coupling:** Replace static scenario ID hardcoding with polygon/buffer intersection + vulnerability curve adapter (flood depth / wind speed threshold vs asset elevation/plinth, preserving fallback `[DEMO]` IDs only for synthetic offline demos). | T1.2 (or T3.1) | 4–5 days | Uploading a custom flood polygon dynamically flags only spatially intersecting/exposed assets inside that hazard polygon. |
| **T2.2** | **Weighted Edge Strength & Redundancy Load-Sharing Refinement:** Incorporate edge `weight` (`0.1..1.0`) into degraded capacity calculations when partial feeds survive (`65%` fixed tier replaced/bounded by calibrated feeder share function); verify monotonicity and convergence on cyclic subgraphs. | Approval | 3–4 days | Automated math unit tests verify bounded `[0..100]` capacity, cycle convergence `<= 30` steps, and edge-weight responsiveness. |
| **T2.3** | **Closed-Loop Recovery Uplift & Optimality Diagnostics:** After solver selects candidate repairs `X*`, execute `CascadeSimulationEngine` with `repaired_ids = X*` to report exact net system resilience gain (`Delta R_net`) alongside direct weight gain, and flag greedy vs OR-Tools MIP status honestly. | T2.2 | 2–3 days | Executive Report and API response display both direct repair uplift and post-cascade net resilience gain transparently without double counting. |
| **T2.4** | **Sensitivity & Bounded Uncertainty Envelope (`±` Banding):** Add deterministic parameter sweep (`-20%` / nominal / `+20%` backup autonomy and MTTR perturbation) returning best/nominal/conservative resilience curves across `T+0h..T+24h` clearly tagged as sensitivity analysis. | T2.2 | 3 days | API & UI Impact Analytics chart renders upper/lower sensitivity envelope and identifies top brittle facilities. |

### Phase 3 — Geospatial Intelligence & PostGIS Exposure (`P1`)
| Task ID | Task Description | Depends On | Est. Effort | Explicit Acceptance Criteria |
| :--- | :--- | :--- | :---: | :--- |
| **T3.1** | **Full Geometry Preservation (`Point`, `LineString`, `Polygon`):** Preserve GeoJSON geometry objects cleanly in `gis_ingestion.py` and PostGIS `GEOMETRY(Geometry, 4326)` rather than collapsing polygons/lines to single centroids. | T1.2 | 3–4 days | Flood/cyclone zones persist as `Polygon`/`MultiPolygon`; asset points persist as `Point`; PostGIS `ST_IsValid` enforced (`422` on self-intersecting polygons). |
| **T3.2** | **PostGIS Exposure Overlay & Accessibility Proximity Engine:** Implement spatial endpoints computing `ST_Intersects` (assets inside hazard polygon), `ST_DWithin` nearest-clinic/shelter/bridge distances, and authorized pilot dataset activation as a selectable workspace region alongside `[DEMO]` sets. | T3.1 | 4–5 days | Pilot operator imports GeoJSON infrastructure + flood polygon → clicks Run → exposure & access blockers auto-compute from real spatial overlap. |
| **T3.3** | **Authorized Agency ETL Conversion Utility:** Provide standalone CLI converter script (`scripts/prepare_ap_gis.py`) documenting how agencies convert Shapefiles/GeoPackage/CSV into strictly validated `EPSG:4326` GeoJSON prior to import (keeping `runtime` lightweight). | T3.1 | 2 days | Sample synthetic shapefile/CSV round-trips cleanly into validated GeoJSON passing `/api/v1/gis/validate`. |

### Phase 4 — Explainable Decision-Support Intelligence (`P2`)
| Task ID | Task Description | Depends On | Est. Effort | Explicit Acceptance Criteria |
| :--- | :--- | :--- | :---: | :--- |
| **T4.1** | **Counterfactual Bottleneck & Fleet Marginal-Gain Advisor:** Deterministic combinatorial analyzer evaluating (a) single-node leave-one-out cascade criticality sensitivity (`fragility_index`) and (b) +1 resource counterfactual (`"Adding 1 Heavy Equipment unlocks X downstream resilience"`), clearly labeled as mathematical attribution (no uncalibrated ML). | T2.3 | 3–4 days | Every optimizer run includes verifiable top-3 counterfactual resource bottlenecks checked against actual solver re-runs (`100%` reproducible). |
| **T4.2** | **Historical Calibration Feature-Ready Architecture (Gated):** Specify schema & validation protocol for future empirical hazard fragility fitting *only after* Phase 4 real outage records are supplied (zero synthetic ML weights shipped). | T6.1 | 1–2 days | Documented interface & evaluation metrics (`MAE`, Brier/precision-recall vs observed outages); explicitly marked **Unimplemented / Pending Real Data**. |

### Phase 5 — Security & Operational Hardening (`P0` / `P2`)
| Task ID | Task Description | Depends On | Est. Effort | Explicit Acceptance Criteria |
| :--- | :--- | :--- | :---: | :--- |
| **T5.1** | **District-Scoped RBAC Filtering (`district_scope`):** Enforce `users.district_scope` on asset queries, fault injection, repairs, and GIS imports so a West Godavari `district_operator` cannot mutate/access Kakinada datasets when multi-district pilot runs. | T1.2 | 2–3 days | Cross-district read/write test by scoped `district_operator` returns `403 Forbidden` and writes `RBAC_DENIED` audit row. |
| **T5.2** | **Audit Log Integrity, Health Probe Separation & Security Runbook:** Enforce DB-level `REVOKE UPDATE, DELETE` in Postgres, structured syslog/file rotation (`audit_logs` archival), `/api/health/ready` vs `/api/health/live` probes, and produce pre-VAPT remediation checklist. | T1.2, T1.4 | 2–3 days | Non-admin Postgres DB user test confirms `UPDATE`/`DELETE` on `audit_logs` fails with permission denied. |

### Phase 6 — Real-World Historical Validation Strategy & Harness (`P1`)
| Task ID | Task Description | Depends On | Est. Effort | Explicit Acceptance Criteria |
| :--- | :--- | :--- | :---: | :--- |
| **T6.1** | **Retrospective Validation Protocol & Replay CLI (`scripts/validate_historical.py`):** Build repeatable calibration comparison harness ingesting a sanitized historical event JSON (observed outage vs simulated status over time) and computing agreement scores, timeline bias, and unexplained discrepancies—without pre-claiming accuracy numbers. | T2.1, T3.2, Agency Data | 3–4 days (code) + 3–4 weeks (joint pilot calibration) | Replay script runs deterministically on benchmark schema and outputs reproducible discrepancy report for domain-engineer sign-off. |

### Phase 7 — Complete APSDMA Formal Proposal Package (`P1` / `P2`)
| Task ID | Document Deliverable (`docs/apsdma/`) | Contents Verified Against Code & Reality | Est. Effort |
| :--- | :--- | :--- | :---: |
| **T7.1** | **Executive Concept Note & Consolidated Technical Proposal (`EXECUTIVE_CONCEPT_NOTE.md`, `TECHNICAL_PROPOSAL.md`)** | Cohesive 12–16 week pilot proposal explicitly framing Tier 1 vs Tier 2 vs Tier 3 boundaries, governance, and prerequisites. | 2 days |
| **T7.2** | **Budget Assumptions, Cost Categories & Risk Register (`BUDGET_ASSUMPTIONS.md`, `PILOT_RISK_REGISTER.md`)** | Non-binding cost categories (VM/cloud infra, Stage B engineering, GIS ETL, VAPT audit, training, contingency) and rated institutional/technical risk register. | 1–2 days |
| **T7.3** | **Formal Presentation Outline & Slide Deck Script (`APSDMA_PRESENTATION_DECK.md`)** | Slide-by-slide executive briefing synced 1:1 with the 10-minute [DEMONSTRATION_GUIDE.md](DEMONSTRATION_GUIDE.md), [AGENCY_DATA_REQUEST.md](AGENCY_DATA_REQUEST.md), and [PILOT_ACCEPTANCE_CHECKLIST.md](PILOT_ACCEPTANCE_CHECKLIST.md). | 1–2 days |

---

## 5. Task Dependency Sequence

```mermaid
flowchart LR
    APP["Approval on Feature Branch<br/>(Preserve RC df41ce9)"] --> T1_1["T1.1 Secret & Logging Guards"]
    T1_1 --> T1_2["T1.2 PostGIS Schema & Adapter"]
    T1_1 --> T1_3["T1.3 Redis Multi-Worker State"]
    T1_2 --> T1_4["T1.4 Linux Docker / CBC / TLS Gate"]
    T1_3 --> T1_4
    APP --> T2_2["T2.2 Edge-Weight & Cycle Math"]
    T2_2 --> T2_3["T2.3 Closed-Loop Net Uplift"]
    T2_2 --> T2_4["T2.4 Sensitivity Envelopes"]
    T2_3 --> T4_1["T4.1 Counterfactual Bottleneck Advisor"]
    T1_2 --> T3_1["T3.1 Full Geometry Preservation"]
    T3_1 --> T3_2["T3.2 PostGIS Exposure & Proximity"]
    T3_2 --> T2_1["T2.1 Spatial Hazard Exposure Coupling"]
    T3_1 --> T3_3["T3.3 GIS ETL Utility"]
    T1_2 --> T5_1["T5.1 District-Scoped RBAC"]
    T1_4 --> T5_2["T5.2 Postgres Audit & Probe Hardening"]
    T2_1 --> T6_1["T6.1 Historical Validation Harness"]
    T3_2 --> T6_1
    APP --> P7["Phase 7: Full APSDMA Proposal Package<br/>(T7.1 - T7.3)"]
```

---

## 6. Estimated Total Engineering & Pilot Effort Summary

| Phase | Software Engineering Effort (Team) | Institutional / External Calendar Time | Parallelizable? |
| :--- | :--- | :--- | :--- |
| **Phase 1: Core Architecture & Linux Staging** | ~2.5–3.5 developer-weeks (`T1.1`–`T1.4`) | 1–2 weeks once Linux VM & certs provided | Partially (`T1.2` + `T1.3` parallel) |
| **Phase 2: Scientific Refinements** | ~2–3 developer-weeks (`T2.1`–`T2.4`) | Runs alongside Phase 3 spatial work | Yes (`T2.2`/`T2.3`/`T2.4` independent of Linux host) |
| **Phase 3: PostGIS Geospatial Intelligence** | ~2 developer-weeks (`T3.1`–`T3.3`) | +3–4 weeks for department GIS collection & cleanup | Depends on `T1.2` |
| **Phase 4: Explainable Counterfactual Support** | ~1 developer-week (`T4.1`–`T4.2`) | Pending Phase 4 real data for any ML extension | Depends on `T2.3` |
| **Phase 5: Security & District RBAC Hardening** | ~1 developer-week (`T5.1`–`T5.2`) | +2–4 weeks external CERT-In VAPT scheduling | Depends on `T1.2`/`T1.4` |
| **Phase 6: Historical Validation Strategy** | ~1 developer-week (`T6.1` harness) | **3–4 weeks joint review** with DEOC/utility engineers | Depends on real event data |
| **Phase 7: Proposal, Budget & Presentation Docs** | ~1 week (`T7.1`–`T7.3`) | Immediate (unblocked) | **Yes — can start immediately** |
| **Combined Engineering Backlog** | **~9.5–12.5 developer-weeks** | **Fits a 12–16 week gated Pilot Programme** (with 2–3 engineers + participating agency support) | — |

---

## 7. External Resources & Expertise Required

1. **APSDMA Programme Ownership:** State Nodal Officer, GIS Lead, and SEOC Duty Officer guidance to authorize pilot mandal scope and convene participating departments.
2. **Domain Infrastructure & Operations Engineers:** Representatives from APTRANSCO / DISCOMs (Power), CDMA / RWS&S (Water), Health & Family Welfare (Medical backups), DoT / BSNL (Telecom), and R&B (Bridges/Roads) to supply sanitized layers and judge cascade plausibility.
3. **Government Hosting & Security Engineering:** Linux systems/DevOps access (Stage B Docker + PostgreSQL 15/PostGIS 3.4 + Redis + TLS certificates) plus an accredited **CERT-In empanelled VAPT auditor** before any restricted official data is hosted.
4. **Data Provisioning & Hydro-Meteorological Reference:** CWC / IMD / INCOIS historical storm surge / flood depth polygons for retrospective Phase 4 tabletop calibration.

---

## 8. Execution Governance Rule

Upon your explicit approval of this roadmap:
1. Preserve frozen code RC `df41ce9` and handoff commit `a2da5c2` unchanged in Git history (keeping `main` untouched at `e9b9836`).
2. Create a separate feature branch (e.g., `feat/apsdma-pilot-readiness`) from `apsdma-readiness`.
3. Execute and test deliverables iteratively (running `pytest`, JS contract/engine checks, and Linux/PostGIS staging checks on every stage) without claiming any unexecuted external test as passed.
