# DIGITWIN – Phase D Public-Demo Live & Regression Acceptance Test Report

**Test Date:** `2026-12-24`  
**Branch Tested:** `feat/apsdma-public-demo-delivery`  
**Mode Tested:** Local Uvicorn (`http://127.0.0.1:8000`) configured with `DIGITWIN_AUTH_MODE=demo` and `DIGITWIN_PUBLIC_DEMO_READONLY=true` + Automated `pytest` suite.

---

## 1. Automated Regression Test Results (`tests/test_digitwin.py`)

- **Command:** `python -m pytest tests/test_digitwin.py -v`
- **Outcome:** **`62 passed, 0 failed, 0 skipped` (`1` Starlette `httpx2` deprecation warning) in `10.04s`**
- **Static & Syntax Verification:**
  - `node --check js/app.js` -> **PASS (`exit 0`)**
  - `node --check static/js/app.js` -> **PASS (`exit 0`)**
  - Byte-for-byte mirror equality (`index.html`, `docs.html`, `js/app.js` == `static/*`) -> **PASS (`ALL_STATIC_MIRRORS_IDENTICAL=True`)**
  - `py_compile` across modified modules (`main.py`, `app/config.py`, `app/core/security.py`, `app/routers/auth.py`, `tests/test_digitwin.py`) -> **PASS (`exit 0`)**
- **New Public Demo Security Test (`test_public_demo_readonly_protection_and_render_contract`):**
  - Verified `/api/health` exposes `"public_demo_readonly": true`.
  - Verified anonymous public visitors receive `200 OK` on `/api/v1/simulation/run`, `/api/v1/optimizer/solve`, `/api/v1/optimizer/counterfactuals`, `/api/v1/simulation/sensitivity`, `/api/v1/export/report/csv`, and `readonly_analyst` demo tokens.
  - Verified anonymous mutations (`POST /api/v1/assets/pwr-4/fault`, `/repair`) and privilege escalation (`district_operator`, `system_admin` on `/auth/demo-token`) return **`HTTP 403 Forbidden`**.

---

## 2. Live Browser Acceptance QA Results (`Chromium` via Browser Subagent)

| # | Acceptance Check | Viewport | Observed Outcome & Evidence | Status |
| :---: | :--- | :---: | :--- | :---: |
| 1 | **Homepage & Disclaimer Banner** | `1440x900` | Persistent `SYNTHETIC [DEMO]` bar, `Public Read-Only • FastAPI` pill, & `APSDMA Guided Demo` button visible with `0` horizontal overflow | **PASS** |
| 2 | **Live APSDMA Decision Brief Card** | `1440x900` | Dynamic card displayed Flood T+0h scenario, `pwr-1`/`wtr-1` vulnerabilities, `#1 Deploy to pwr-1 (0h–6h)`, and `+30% (21.2% + 8.8%)` uplift | **PASS** |
| 3 | **GIS Map & Synthetic Asset Load** | `1440x900` | Bhimavaram rendered `22` asset markers + EPSG:4326 Flood Polygon (`70%` Resilience, `13 OK | 6 Backup | 3 Down`) | **PASS** |
| 4 | **Region Switching & Empty Diagnostic** | `1440x900` | `Palakollu` (`10` assets), `Kaza` (`0` assets + `No Geolocated Assets Found` card), & `Bhimavaram` (`22` assets) switched cleanly | **PASS** |
| 5 | **Flood Cascade & Dependency Graph (`T+4h`)** | `1440x900` | Guided Demo Stage 2 stepped clock to `T+4h` (`58%` Resilience, `7 Down`), rendered SVG `5 Sector Lanes • 22 Nodes • 30 Feeders` | **PASS** |
| 6 | **Cyclone Cat-4 & Recovery Optimizer** | `1440x900` | Stage 3 triggered `215 km/h` / `12 km` surge (`50%` Resilience, `10 Down`), populated 12-row recovery queue (`#1 pwr-2`) & strategy matrix (`+26.7%`) | **PASS** |
| 7 | **T4.1 Counterfactual Bottleneck Advisor** | `1440x900` | Populated leave-one-out fragility rankings (`#1 pwr-2 +4.7%`, `#2 wtr-4 +4.7%`) & `7` marginal `+1` resource counterfactuals | **PASS** |
| 8 | **M2.4 Bounded Sensitivity Sweep** | `1440x900` | Stage 4 rendered Impact charts + `±20%` envelope (`38.8% / 49.8% / 67.1%`, `0/19` infeasible, `95.58 ms`) + tornado drivers + action stability rows | **PASS** |
| 9 | **Session-Only Read-Only Fault Protection** | `1440x900` | Telemetry drawer fault injection updated metrics locally via session-only mode (`shared demo DB protected` toast), `0` HTTP `403`/`5xx` client errors | **PASS** |
| 10 | **Executive Report & CSV Export** | `1440x900` | Modal rendered breakdown (`12`-row queue, `+26.7%`), in-place CSV download succeeded without navigating away from `/` | **PASS** |
| 11 | **Backend Health & Readiness Probes** | N/A | `/api/health` (`200`, `public_demo_readonly: true`), `/api/health/ready` (`200`, `database_ready: true`) | **PASS** |
| 12 | **Secret Hygiene & Console Integrity** | All | `0` JS console errors across entire session; `0` failed `/api/` requests; zero secrets exposed in DOM/HTML | **PASS** |
| 13 | **Mobile Layout** | `390x844` | Clean reload (`200`), compact mobile hazard controls, disclaimer banner, region picker, and Leaflet map rendered with zero horizontal overflow | **PASS** |

---

## 3. Linux CI Execution Status (Target: `feat/apsdma-public-demo-delivery`)
- Pending push of `feat/apsdma-public-demo-delivery` in **Phase F** (will verify live `OR-Tools SCIP 10.0.0`/`Cbc 2.10.12` + `PostGIS 3.4.3` + `Redis 7` + `Nginx 1.27` on Ubuntu 24.04 across all `62` tests).
