# DIGITWIN – Final Live Render Deployment Acceptance Report

**Verification Timestamp:** `2026-12-24T01:41:32+05:30` (`2026-12-23T20:11:32Z`)  
**Public HTTPS URL:** `https://digitwin-apsdma-demo.onrender.com`  
**Swagger / OpenAPI URL:** `https://digitwin-apsdma-demo.onrender.com/docs`  
**Render Blueprint:** `digitwin-apsdma-demo` (`exs-dcm2e8mq1p3s73cqgu5g` · sync `exe-dcm2e8mq1p3s73cqgudg`)  
**Render Web Service:** `digitwin-apsdma-demo` (`srv-dcm2ga2fngtc73e93bs0` · deploy `dep-dcm2gaafngtc73e93cs0`)  
**Repository & Branch:** `Itsmok/DIGITWIN-Emergency-Infrastructure` · `feat/apsdma-public-demo-delivery` (`9e2361480f2bd312a1065d8c0a832ac63d5e6d95`)

> **PROTOTYPE REALITY NOTICE:** `https://digitwin-apsdma-demo.onrender.com` is a **synthetic (`[DEMO]`), non-operational** APSDMA demonstration instance running in **Public Read-Only** mode (`DIGITWIN_PUBLIC_DEMO_READONLY=true`). It uses synthetic West Godavari datasets (`Bhimavaram` 22 assets, `Palakollu` 10 assets) and is not connected to live APSDMA SCADA/IMD telemetry.

---

## 1. Render Blueprint, Docker, Storage & Cost Verification

| Check Item | Verified Result | Source Evidence |
| :--- | :--- | :--- |
| **Deployment Method** | Render Blueprint (`exs-dcm2e8mq1p3s73cqgu5g`) | Render Dashboard `/blueprint/exs-dcm2e8mq1p3s73cqgu5g` |
| **Repo & Branch** | `Itsmok / DIGITWIN-Emergency-Infrastructure` · `feat/apsdma-public-demo-delivery` (`9e23614`) | Service Overview |
| **Docker Build** | `Docker` (`./Dockerfile`, `python:3.11-slim`, non-root user `digitwin`, `ortools-9.15.6755`, duration `1m 35s`) | Deploy `dep-dcm2gaafngtc73e93cs0` logs |
| **Runtime Startup** | `auth_mode=demo, ortools=True, env_users=0, postgres=False`; bound `0.0.0.0:10000` (`$PORT`), `GET /api/health/live` -> `200 OK`, `GET /` -> `200 OK` (`Deploy succeeded \| Live`) | Runtime logs |
| **Health Check & Auto-Deploy** | Health Check Path: `/api/health/live`; Auto-Deploy: `Off`; Region: `Oregon (US West)` | Service Settings |
| **Environment Variables** | `HOST=0.0.0.0`, `UVICORN_WORKERS=1`, `DIGITWIN_AUTH_MODE=demo`, `DIGITWIN_PUBLIC_DEMO_READONLY=true`, `DIGITWIN_REQUIRE_REDIS=false`, `DIGITWIN_RATE_LIMIT_RPM=120`, `SQLITE_DB_PATH=/app/data/digitwin.db`, `DIGITWIN_SECRET_KEY=[MASKED]` | Render Environment Tab (`render.yaml`) |
| **Persistent Disk / SQLite** | **No Persistent Disk attached** (`/app/data/digitwin.db` uses ephemeral Free-tier storage; DB re-seeds synthetic baseline cleanly on boot/wake; runtime writes do not survive restarts/spin-down) | Render Disks Tab (`Disks are not supported for free compute plans`) |
| **Plan, Costs & Free Limits** | `Free` plan (`$0.00/mo`); **15-min idle spin-down** (`>= 50s` cold-start delay), **750 Free instance hours/month** cap; zero paid upgrades approved | Service Overview + Render Free Tier terms |

---

## 2. Live Public REST API & Read-Only Security Verification

Executed directly against `https://digitwin-apsdma-demo.onrender.com`:

| Endpoint | Request / Check | Observed HTTP & Payload Evidence | Status |
| :--- | :--- | :--- | :---: |
| `GET /api/health` | Service status, security headers | **200 OK** · `auth_mode="demo"`, `public_demo_readonly=true`, `ortools_available=true`, `database_backend="sqlite3"`, `journal_mode="wal"`, `assets_seeded=32`, `edges_seeded=42`; headers: `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy: strict-origin-when-cross-origin`, `permissions-policy: geolocation=(), camera=(), microphone=()` | **PASS** |
| `GET /api/health/live` | Liveness probe | **200 OK** · `{"status":"alive","version":"1.1.0-apsdma-pilot"}` | **PASS** |
| `GET /api/health/ready` | Readiness probe | **200 OK** · `{"status":"ready","database_ready":true,"redis_ready":true,...}` | **PASS** |
| `GET /api/v1/auth/mode` | Anonymous caller principal & secret flag | **200 OK** · `has_configured_secret=true` (boolean only), `current_principal={"username":"public_demo_viewer","role":"readonly_analyst","district_scope":"all","authenticated":"false"}` | **PASS** |
| `POST /api/v1/auth/demo-token` | Escalation probe (`district_operator`, `system_admin`) | **403 Forbidden** · `Public read-only demonstration mode restricts evaluation tokens to 'readonly_analyst'.` | **PASS** |
| `POST /api/v1/assets/pwr-4/fault` | Anonymous asset fault write probe | **403 Forbidden** · `Role 'readonly_analyst' lacks permission for this operation...` | **PASS** |
| `POST /api/v1/assets/pwr-4/repair` | Anonymous asset repair write probe | **403 Forbidden** · `Role 'readonly_analyst' lacks permission for this operation...` | **PASS** |
| `GET /api/v1/auth/users` | Anonymous user list probe | **403 Forbidden** · `Role 'readonly_analyst' lacks permission for this operation...` | **PASS** |
| `GET /api/v1/audit/logs` | Anonymous audit log read probe | **403 Forbidden** · `Role 'readonly_analyst' lacks permission for this operation...` | **PASS** |
| `POST /api/v1/simulation/run` | Flood baseline (`bhimavaram`, `T+0h`) | **200 OK** · deterministic simulation response | **PASS** |
| `POST /api/v1/optimizer/solve` | Cyclone MIP solve (`bhimavaram`, `12 km`, `T+2h`) | **200 OK** · `solver_engine="Google OR-Tools MIP Solver (SCIP Branch & Bound — Optimal)"`, `optimization_status="OPTIMAL"`, `is_mathematically_optimal=true`, `net_resilience_gain_pct=30.0` | **PASS** |

---

## 3. Live Browser Acceptance QA (`https://digitwin-apsdma-demo.onrender.com/`)

Tested independently in Chromium across desktop (`1440x900`) and mobile (`390x844`):

| # | Check Area | Viewport | Observed Live Behavior | Status |
| :---: | :--- | :---: | :--- | :---: |
| 1 | **Disclaimer & Shell** | `1440x900` | `HTTP 200`; `SYNTHETIC [DEMO]` top strip, `Public Read-Only • OR-Tools MIP` pill, `APSDMA Guided Demo`, and `APSDMA Decision Brief (Simulated)` rendered with zero overflow (`1440px`) | **PASS** |
| 2 | **GIS & Region Switching** | `1440x900` | `Bhimavaram` (`22` asset markers + EPSG:4326 Flood Polygon, `70%` Resilience), `Palakollu Coastal` (`10` asset markers), `Kaza` (`0` markers + `No Geolocated Assets Found`), return to `Bhimavaram` (`22` markers) | **PASS** |
| 3 | **Guided Demo Stage 2 (`Flood T+4h..5h`)** | `1440x900` | SVG Dependency Graph rendered (`5 Sector Lanes • 22 Nodes • 30 Feeders`); stepping `+1h` to `T+5h` depleted backups and dropped Resilience `70% -> 58%` (`13 OK \| 2 Backup \| 7 Down`) | **PASS** |
| 4 | **Stage 3 (`Cat-4 Cyclone`, Optimizer & `T4.1`)** | `1440x900` | Switched to Cat-4 Cyclone (`50%` Resilience, `10 Down`); `SCIP` solver returned `OPTIMAL` (`12` queued, `5` scheduled, `+29.0%` net uplift: `23.5%` direct + `5.5%` cascade); `T4.1` top fragility nodes `#1 pwr-2 +4.7%`, `#2 wtr-4 +4.7%`, `#3 tel-1 +3.9%` + marginal `+1 techs` unlock | **PASS** |
| 5 | **Stage 4 (`Impact` & `M2.4` Sensitivity)** | `1440x900` | Rendered Impact Analytics + `±20%` OAT sweep (`19 runs`, `4109.46 ms`, `0 / 19` infeasible, envelope `38.8% / 49.8% / 67.1%`, top driver `Cyclone Radial Reach` `17.3 pts` swing, stability table) | **PASS** |
| 6 | **UI Session-Only Read-Only Guards** | `1440x900` | Repair & Inject Fault displayed `session-only; shared demo DB protected` toasts, updated local session resilience (`50% -> 35%`), and triggered zero DB mutations or errors | **PASS** |
| 7 | **Executive Report & CSV Export** | `1440x900` | Report modal opened cleanly; `Export CSV` downloaded `DIGITWIN_Assessment_bhimavaram_*.csv` in place without leaving `/` | **PASS** |
| 8 | **OpenAPI Swagger Docs (`/docs`)** | `1440x900` | `https://digitwin-apsdma-demo.onrender.com/docs` loaded `HTTP 200` (`OAS 3.1`, `/openapi.json`) | **PASS** |
| 9 | **Console, Network & Secret Hygiene** | All | `0` JS console errors; `0` HTTP `4xx`/`5xx` `/api/` failures across interactive flows; zero password fields, admin login prompts, or secret keys in DOM | **PASS** |
| 10 | **Mobile Responsive Layout** | `390x844` | Clean reload (`HTTP 200`), compact controls, `SYNTHETIC [DEMO]` banner, region picker, and Leaflet GIS map rendered cleanly with zero horizontal overflow (`390.4px` matched container width under 125% DPI) | **PASS** |

---

## 4. Operational Caveats & Acceptance Verdict
- **Deployment Acceptance Verdict:** **ACCEPTED (Live Public Synthetic Demonstration Instance).**
- **Caveats for Reviewers:**
  1. Hosted on Render `Free` plan (`$0.00/mo`): instances spin down after `15` minutes of inactivity (`~50s+` cold wake) and use ephemeral SQLite storage (`32` synthetic assets are automatically seeded fresh on container start).
  2. Not approved for live APSDMA PII, real district telemetry, or operational dispatch; any Tier 2 institutional pilot requires dedicated APSDC/NIC or paid PostgreSQL/PostGIS + Redis infrastructure as specified in [`FINAL_DEPLOYMENT_GUIDE.md`](../FINAL_DEPLOYMENT_GUIDE.md).
