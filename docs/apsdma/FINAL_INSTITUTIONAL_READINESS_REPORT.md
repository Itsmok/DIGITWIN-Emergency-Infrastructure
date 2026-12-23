# DIGITWIN – Final Institutional Readiness Report for APSDMA

**Prepared For:** Andhra Pradesh State Disaster Management Authority (APSDMA), Government of Andhra Pradesh  
**Repository:** `DIGITWIN-Emergency-Infrastructure`  
**Feature Branch:** `feat/apsdma-phase2-scientific-validation`  
**Prepared Date:** `2026-12-23`  
**Baseline Preservation:** `main` (`e9b9836`), `apsdma-readiness` (`700e439`), and `feat/apsdma-pilot-readiness` (`6ce7e84`) remain completely untouched; zero deployment to Netlify or production infrastructure occurred.

---

## 1. Executive Readiness Statement

**DIGITWIN (Digital Twin for Emergency Infrastructure and Disaster Resilience)** has completed its technical architecture implementation (Phase 1A/1B), scientific validation milestones (`M2.1`–`M2.5`), explainable counterfactual optimization advisor (`T4.1`), fail-closed operational readiness probes (`T5.2`), retrospective historical validation replay CLI (`T6.1`/`T4.2`), live desktop/mobile browser QA, and Ubuntu 24.04 Linux integration verification.

To maintain strict institutional honesty for government evaluation:

| Readiness Tier | Definition & Intended Use | Current Status | Blocking Dependencies / Evidence Boundary |
| :--- | :--- | :---: | :--- |
| **Tier 1: Government Technical Demonstration & Proposal** | Live tabletop demonstration using `Synthetic [DEMO]` corridors (`Bhimavaram: 22`, `Palakollu: 10`, `Kaza: 0`) | **COMPLETE & VERIFIED** | Verified locally (`61 passed` pytest, live Chromium QA `0` console errors) and on Ubuntu CI (`Run 51284034279`) |
| **Tier 2: Controlled District Institutional Pilot (12–16 Weeks)** | Non-operational shadow pilot in 1–2 coastal/delta mandals using sanitized agency GIS layers | **SOFTWARE READY; GATED ON EXTERNAL INPUTS** | Requires sanitized AP departmental GIS/feeder/outage data (`AGENCY_DATA_REQUEST.md`), APSDMA/APSDC hosting VM/Docker host, CA TLS certs, and utility engineer sign-off |
| **Tier 3: Operational Government Production (SEOC/DEOC)** | Authoritative emergency dispatch / automated live SCADA/IMD integration | **OUT OF CURRENT SCOPE** | Requires completed Tier 2 pilot Go/No-Go validation, formal Government sanction, CERT-In empanelled VAPT closure, SOC/SIEM & HSM/KMS secrets vault |

> **IMPORTANT DISCLAIMER:** All infrastructure locations, capacities, repair hours, costs, and damage scenarios preloaded in this repository are **synthetic demonstration (`[DEMO]`) values**. DIGITWIN contains **no machine learning or predictive AI**; it is a deterministic network simulation, geospatial overlay, and mathematical optimization decision-support system. Nothing in this document implies prior APSDMA endorsement or validated real-world prediction accuracy.

---

## 2. Core Technical Capabilities Delivered & Verified

1. **Dual-Backend Spatial & Relational Persistence (`app/database.py`, `app/migrations/`):**
   - Full PostgreSQL `15` + `PostGIS 3.4.3` runtime integration alongside `SQLite WAL` single-node demo compatibility.
   - Forward & rollback DDL migrations (`001_postgis_schema.sql`, `002_rollback.sql`) storing true `EPSG:4326` PostGIS `Geometry` alongside geojson shapes, revoked token identifiers (`revoked_tokens`), and trigger-enforced append-only `audit_logs`.
2. **Scientifically Grounded Simulation & Optimization Core (`M2.1`–`M2.5`):**
   - **M2.1 Cascade Engine (`app/core/graph_engine.py`):** Double-buffered synchronous state propagation (insertion-order invariant), explicit per-service-class (`PWR`/`WTR`/`TEL`/`ACCESS`) redundancy rules, edge-weight capacity degradation ($1 - w_e(1 - a_u)$), legitimate mutual feedback cycle support, and full parity with offline `js/app.js`.
   - **M2.2 Spatial Hazard Engine (`app/core/spatial_hazard.py`):** Exact PostGIS `ST_Intersects` / `ST_Distance::geography` / `ST_IsValid` / `ST_PointOnSurface` coupled with synchronized Leaflet hazard polygons/radii and pure-Python geometry parity.
   - **M2.3 Closed-Loop Optimizer (`app/core/optimizer.py`):** Native Linux `OR-Tools SCIP 10.0.0` & `Cbc 2.10.12` Mixed-Integer Programming with road-access precedence scheduling (`trn-3 -> pwr-1`), honest `makespan_hours`, closed-loop direct vs. indirect uplift accounting, and explicit suboptimal heuristic fallback labelling.
   - **M2.4 Bounded Sensitivity Analysis (`app/core/sensitivity.py`):** 12-item provenance register (`synthetic_assumption` vs `observed_or_external` vs `unknown`), bounded OAT sweeps & deterministic seeded ensembles (`MAX_ALLOWED_SCENARIOS = 80`), action stability metrics, tornado UI chart, and concave/MultiPolygon `ST_PointOnSurface` JS parity.
   - **M2.5 Authoritative AP Data Coupling & Replay (`app/core/gis_workspace.py`, `scripts/prepare_ap_gis.py`, `scripts/validate_historical.py`):** Agency GeoJSON/CSV ETL CLI, isolated GIS workspace simulation (`POST /api/v1/gis/datasets/{dataset_id}/simulate`) supporting explicit edges + opt-in PostGIS `ST_DWithin` proximity inference + physical fragility evaluation when agency thresholds are supplied, and retrospective historical validation replay comparator (`T6.1`/`T4.2`).
3. **Explainable Bottleneck & Marginal Resource Advisor (`T4.1`):**
   - `app/core/counterfactuals.py` & `POST /api/v1/optimizer/counterfactuals` compute leave-one-out single-node fragility rankings and `+1` marginal resource / `+4h` shift counterfactuals mirrored identically in the interactive UI.
4. **Defense-in-Depth Government Security & Observability (`T5.2`, Phase E):**
   - `DIGITWIN_AUTH_MODE=strict` fail-closed boot enforcement, 5-role RBAC with strict server-side `district_scope` isolation across all district-scoped routes and exports, Redis multi-worker shared rate limits (`120 RPM`) & login lockouts, fail-closed `503` readiness probe (`/api/health/ready`), CSV formula neutralization, HTML escaping, and non-root Nginx TLS 1.2/1.3 Compose isolation.

---

## 3. Summary of Independent Verification Evidence

- **Ubuntu 24.04 Linux CI (`GitHub Actions` Run `51284034279` on `a7df708`):** `61/61` unique automated tests passed (`57` in-container with `PostGIS 3.4.3` & `OR-Tools 9.15.6755` `SCIP 10.0.0`/`Cbc 2.10.12` + `5` host `.ci-venv` Node.js `v22.23.5` parity/counterfactual tests), plus live Compose multi-worker Redis/Nginx TLS verification (`401`/`403`/`422`/`200`/`429` at request `#121`).
- **Windows Regression & Benchmark Suite (`61 passed, 1 warning in 8.81s`):** Verified after post-QA frontend JS fixes (`useBackendAPI` -> `state.apiAvailable` / `API_PREFIX` / `getApiHeaders` and in-place CSV Blob download), `node --check`, and byte-identical `static/` mirror equality.
- **Live Evaluator Browser QA (`http://127.0.0.1:8000`):** Verified desktop (`1440x900`) and mobile (`390x844`) layouts, Bhimavaram/Palakollu/Kaza switching, Flood/Cyclone simulation, OR-Tools/Heuristic strategy trade-offs, T4.1 Counterfactual Bottleneck Advisor (`Analyze Bottlenecks`), M2.4 Bounded Sensitivity Sweep (`Run Sensitivity Sweep`), and in-place CSV export with **zero browser console errors**.

*(Final recommendation: **PROCEED TO CONTROLLED PILOT SCOPING** with APSDMA SEOC subject to provisioning an authorized Linux/APSDC staging VM, sanctioned departmental datasets via `AGENCY_DATA_REQUEST.md`, and formal CERT-In VAPT prior to hosting sensitive utility coordinates.)*
