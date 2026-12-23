# DIGITWIN – Final Independent Acceptance Audit
## Post-Completion Technical Verification & APSDMA Submission Readiness Review

**Audit Perspective:** Independent Technical Reviewer (Verification against actual source, Git state, GitHub Actions artifacts, and reproduced tests — zero reliance on unverified claims).  
**Repository:** `DIGITWIN-Emergency-Infrastructure`  
**Audited Branch:** `feat/apsdma-phase2-scientific-validation`  
**Baseline Audited:** `b7fa0e79bca829e340d1a1ee1e8b039b50187a14` (plus post-audit code & test remediations committed sequentially on this branch).  
**Protected Branches Verified Untouched:** `main` (`e9b9836b664b8987e675c9f7a1071101ece7846c`), `apsdma-readiness` (`700e4396062a0864d0cb067147f69b22ee925f65`), `feat/apsdma-pilot-readiness` (`6ce7e84788233c90b680ccf5e3d11bf42b088241`).

---

## 1. Executive Verdict

- **Tier 1 (APSDMA Technical Demonstration & Formal Proposal):** **APPROVED FOR SUBMISSION**, strictly framed as an interactive synthetic-data (`[DEMO]`) decision-support prototype.
- **Tier 2 (Controlled District Institutional Pilot):** **CONDITIONALLY READY FOR PILOT SCOPING (SOFTWARE & STAGING ARCHITECTURE VERIFIED)** — core backend/spatial/MIP software (`SCIP 10.0.0`, `Cbc 2.10.12`, `PostGIS 3.4.3`, `Redis 7`, `Nginx 1.27` TLS) is verified on Ubuntu 24.04 CI; field pilot operation remains **gated on external prerequisites** (sanitized AP agency GIS/feeder/outage data, APSDC/NIC staging VM + CA TLS certificates, non-owner runtime DB role separation, browser CSP policy, and formal CERT-In VAPT).
- **Tier 3 (Operational Government Production):** **OUT OF SCOPE / NOT APPROVED** until Tier 2 pilot KPIs, external VAPT, and government sanction are completed.

Four concrete technical defects (spatial fragility zone locality, client counterfactual custom-incident bypass, external GIS provenance demo-template flag & CSV attribute stripping, and historical replay zero-TP precision edge case) plus documentation precision gaps were discovered during independent code inspection and **remediated with regression tests and full re-verification**.

---

## 2. Independent Verification & Evidence Register

| Check Domain | Exact Source / Artifact Inspected | Observed Status | Independent Classification |
| :--- | :--- | :---: | :--- |
| **Git & Remote Integrity** | `git rev-parse`, `git ls-remote origin`, `git status -sb` | `HEAD == origin == b7fa0e7` prior to audit fixes; protected SHAs unchanged; clean tree | **Independently Verified** |
| **Ubuntu 24.04 Linux CI Run `51286091571`** | CI workflow logs (`154,940` bytes), `compose_ps.txt`, `phase2_pytest_linux.txt`, `phase2_js_parity_linux.txt`, `phase2_live_stack_check.txt`, `phase2_m24_live_https.txt`, `phase2_solver_and_postgis_report.json` | All jobs/steps `completed / success`; 4 Compose containers healthy (`digitwin`, `postgis`, `redis`, `proxy`), only `80`/`443` host-mapped | **Independently Verified** |
| **OR-Tools SCIP & CBC Optimality** | `app/core/optimizer.py`, `phase2_solver_and_postgis_report.json` | `SCIP 10.0.0` & `Cbc 2.10.12` solve knapsack trap (`100.0`, `[0,1,1]`) and 7 scenario benchmarks identically; beat greedy on 5/7 cases; `require_mip=True` rejects silent fallback | **Tested & CI-Verified** |
| **PostGIS `3.4.3` Spatial Parity** | `app/core/spatial_hazard.py`, `app/core/gis_workspace.py`, `001_postgis_schema.sql`, `002_rollback.sql` | `ST_Intersects`, `ST_Distance::geography` (`62.476 m` max sphere delta, `0` boundary flips), concave `ST_PointOnSurface`, `ST_DWithin` SQL query verified live | **Tested & CI-Verified** |
| **Redis & Dual-Worker HTTPS Proxy** | `phase2_live_stack_check.txt`, `phase2_compose_logs.txt` | Observed distinct Uvicorn worker PIDs `['10', '9']` behind Nginx TLS; cross-worker JWT revocation, brute-force lockout (`429`), and shared Redis `120 RPM` throttling at request `#121` | **Tested & CI-Verified** |
| **Live Browser QA (`http://127.0.0.1:8000`)** | Chromium Desktop (`1440x900`) & Mobile (`390x844`) | `0` JS console errors post-fix; Bhimavaram/Palakollu/Kaza isolation, Cyclone/Flood, Strategy Switch, `T4.1` `Analyze Bottlenecks`, `M2.4` `Run Sensitivity Sweep`, and CSV Blob download verified | **Demonstrated & Verified** |
| **External Government Data / CERT-In VAPT** | `app/seed_data.py`, `AGENCY_DATA_REQUEST.md` | Zero live AP utility GIS/outage records present; zero third-party VAPT run | **Pending External Validation & Approval** |

---

## 3. Audit Findings, Fixes Applied & Verification Results

### Finding AUD-01 (MEDIUM — Scientific Spatial Bug, **FIXED & RETESTED**)
- **Defect:** `evaluate_physical_fragility_if_supplied()` (`app/core/gis_workspace.py:162-196`) previously computed one global `max(depth_m)` and `max(wind_gust_kmph)` across all polygons in `hazard_features` instead of intersecting each asset against the polygon(s) covering its coordinates. Consequently, an asset inside shallow Zone A (`0.2 m`) would inherit deep Zone B (`2.5 m`) inundation depth if both zones existed in the same workspace. Additionally, `app/routers/gis.py:356-365` subtracted `calibrated_surviving_ids` without adding `calibrated_shock_ids` when wind-design thresholds triggered.
- **Fix Applied:** Matched each exposed asset cleanly via `point_intersects_geojson()` against intersecting hazard polygons (`app/core/gis_workspace.py`) and merged `calibrated_shock_ids` before subtracting survivors (`app/routers/gis.py`).
- **Verification:** Added multi-zone local fragility regression assertion in `test_m25_gis_workspace_simulation_provenance_and_fragility` (`a-shallow` in `0.2 m` zone survives while `a-deep` in `2.5 m` zone shocks); **PASSED**.

### Finding AUD-02 (MEDIUM — Client Scientific/UI Parity Defect, **FIXED & RETESTED**)
- **Defect:** `window.runCounterfactualAdvisorUI()` (`js/app.js:2291`) called backend `/api/v1/optimizer/counterfactuals` whenever `state.apiAvailable === true` without checking `state.customIncidents.length === 0`. If an evaluator injected a session custom incident in the UI and clicked `Analyze Bottlenecks`, the backend silently ignored the custom incident (unlike `fetchAndRenderOptimizer()`).
- **Fix Applied:** Updated `js/app.js:2291` and synced `static/js/app.js` to guard `if (state.apiAvailable && state.customIncidents.length === 0)`, routing custom-incident runs through `computeLocalCounterfactualsJS()`.

### Finding AUD-03 (MEDIUM — Data Provenance & CSV Ingestion Attribute Drop, **FIXED & RETESTED**)
- **Defect:** `validate_geojson_payload()` (`app/core/gis_ingestion.py:208`) hardcoded `"is_authorized_demo_template": True` even for external AP department uploads, and `csv_to_geojson_collection()` (`lines 213-240`) dropped calibration fields (`backup_cap_hours`, `backup_minutes`, `repair_time_hrs`, `repair_time_minutes`, `plinth_elevation_m`, `flood_failure_depth_m`, `wind_design_kmph`, `depth_m`, `wind_gust_kmph`, `depends_on`) when CSV was uploaded directly to `POST /api/v1/gis/import/csv`.
- **Fix Applied:** Scoped `is_authorized_demo_template` strictly to explicit `[DEMO]`/`[TEMPLATE]`/`SYNTHETIC` tags and ported unit-normalized calibration parsing into `csv_to_geojson_collection()`, plus added explicit cross-district `403` export `dataset_id` test assertions in `tests/test_digitwin.py`.

### Finding AUD-04 (LOW — Historical Replay Zero-TP Precision Metric, **FIXED & RETESTED**)
- **Defect:** `evaluate_historical_replay()` (`app/core/historical_replay.py:93`) returned `disruption_precision = 1.0` when `tp == 0` and `fp == 0` even when `fn > 0` (meaning a null predictor predicting zero disruptions during an outage scored `100%` precision).
- **Fix Applied:** Corrected precision formula to `1.0 if fn == 0 else 0.0` when `tp + fp == 0` (`test_m25_agency_etl_cli_and_historical_replay_harness` regression added and **PASSED**).

### Finding AUD-05 (LOW/MEDIUM — Documentation Precision & PostgreSQL Role Caveat, **FIXED**)
- **Findings:**
  1. `FINAL_SECURITY_AUDIT_REPORT.md` & `FINAL_KNOWN_LIMITATIONS.md` should state explicitly that while `trg_audit_logs_immutable` blocks SQL `UPDATE`/`DELETE`, PostgreSQL `table owner` (`digitwin_app` in `001_postgis_schema.sql`) and superusers retain `DISABLE TRIGGER` capability until a separate non-owner runtime DB role (`REVOKE UPDATE, DELETE`) is provisioned in production.
  2. `FINAL_TEST_AND_BENCHMARK_REPORT.md` needed to reference Run `51286091571` (`498.51 ms`, exact names of all `4` skipped Node.js tests inside the Python container, which passed in the host Node.js step).
- **Fix Applied:** Updated all three documents accurately with zero overstatement.

---

## 4. Test Reproduction & Skipped-Test Investigation

### Skipped Tests Investigation (`phase2_pytest_linux.txt`)
Inside `digitwin-platform` (`python:3.11-slim`), **`57 passed, 4 skipped`**:
1. `test_m21_python_javascript_engine_parity` (`SKIPPED` in container — Node.js absent in minimal Python image)
2. `test_m23_python_javascript_optimizer_parity` (`SKIPPED` in container — Node.js absent)
3. `test_m24_recommendation_robustness_and_python_javascript_sensitivity_parity` (`SKIPPED` in container — Node.js absent)
4. `test_m24_irregular_concave_polygon_hole_and_multipolygon_parity` (`SKIPPED` in container — Node.js absent)

*(All `4` skipped parity tests + `test_t41_counterfactual_bottleneck_and_marginal_resource_advisor` immediately execute and PASS `5 / 5` in the Ubuntu host `.ci-venv` step using `Node.js v22.23.5` -> **`61/61` unique automated tests passed**.)*

### Local Windows Reproduction After Audit Remediations
- **Full Pytest Suite:** `python -m pytest tests/test_digitwin.py -v` → **`61 passed, 1 warning in 12.76s`** (`0` skipped locally because Windows host has Node.js).
- **Reproduced Scaling & Concurrency Benchmark (`scripts/benchmark_load.py`, Windows heuristic fallback):**
  - `22 nodes (Bhimavaram seed)`: `sim=23.88ms`, `opt=112.57ms`, `peak_mem=0.30MB`
  - `100 nodes (Synthetic district)`: `sim=248.90ms`, `opt=1889.46ms`, `peak_mem=1.29MB`
  - `500 nodes (Synthetic multi-mandal)`: `sim=1302.81ms`, `opt=8366.83ms`, `peak_mem=6.71MB`
  - `12-worker Concurrent API` (`36` requests): `36/36 HTTP 200` in `894.6ms` (`p50=205.49ms`, `p95=473.04ms`, `max=496.88ms`)
- **Python Compile, JS Syntax & Static Mirror Equality:** Clean exit `0`, `js/app.js == static/js/app.js` byte-identical.

---

## 5. Remaining External Blockers (Non-Code Prerequisites)
1. **Sanitized District Datasets (`AGENCY_DATA_REQUEST.md`):** Validated APTRANSCO/EPDCL/RWS&S/Health/DoT/R&B coordinates, dependencies, plinth elevations, and `1–2` historical cyclone/flood logs (`scripts/validate_historical.py`).
2. **Government Hosting Infrastructure:** Ubuntu staging VM at APSDC/NIC with CA TLS certificates, hardened KMS/Vault secrets, separate non-owner PostgreSQL runtime role, browser CSP headers, and SOC/SIEM log shipping.
3. **Independent Security Accreditation:** Formal **CERT-In empanelled VAPT** sign-off before hosting non-public district infrastructure data.

---

## 6. Final Submission Recommendation
**APPROVE** submission of branch `feat/apsdma-phase2-scientific-validation` as:
- **Complete Technical Demonstration Prototype (Tier 1)** for APSDMA review; and
- **Technically Audited Controlled Pilot Candidate (Tier 2)** ready to enter formal data-sharing and staging VM onboarding once APSDMA approves pilot scope.
