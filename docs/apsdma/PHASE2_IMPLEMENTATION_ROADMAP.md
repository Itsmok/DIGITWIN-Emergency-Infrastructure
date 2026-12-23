# DIGITWIN – Phase 2 Scientific Validation & Implementation Roadmap

**Branch:** `feat/apsdma-phase2-scientific-validation` (branched cleanly from verified Phase 1B commit `6ce7e84`)  
**Principle:** Deliver scientifically defensible improvements in small, testable milestones using **synthetic benchmark scenarios** before external government datasets arrive—without weakening Phase 1B CI/security guarantees or inventing unvalidated ML claims.

---

## 1. Milestone Plan & Engineering Scope (Prioritized by Scientific Impact)

| Milestone | Title | Fixes Audit Findings | Testable with Synthetic Data Today? | Depends On | Est. Effort |
| :--- | :--- | :--- | :---: | :--- | :---: |
| **M2.1** | **Deterministic Double-Buffered Cascade Engine & Service-Class Redundancy** | S2.2, S2.3, S3.1, S7.2 | **COMPLETED & LINUX-VERIFIED** (Run `50235465214`) | Approval | 3–4 dev days |
| **M2.2** | **Spatial Polygon & Surge Exposure Coupling + Geometry Validity (`ST_IsValid` / `ST_PointOnSurface`)** | S1.1, S1.2, S5.2 | **COMPLETED & LINUX-VERIFIED** (`PostGIS 3.4.3`, Run `50235465214`) | M2.1 | 4–5 dev days |
| **M2.3** | **Closed-Loop Recovery Uplift, Sequential Precedence Makespan & Heuristic Gap Check** | S4.2, S4.3 | **COMPLETED & LINUX-VERIFIED** (`SCIP 10.0.0`, `Cbc 2.10.12`, Run `50235465214`) | M2.1 | 3–4 dev days |
| **M2.4** | **Bounded Sensitivity & Parameter Uncertainty Envelope (`±20%` Perturbation)** | S6.2 (zero uncertainty/sensitivity bounds) | **COMPLETED & VERIFIED** (`57/57` unique tests in Run `51281539311` + `SCIP`/`CBC` parity) | M2.1, M2.3 | 2–3 dev days |
| **M2.5** | **GIS-to-Twin Workspace Activation, Agency ETL CLI & Historical Replay CLI (`T3.2`, `T3.3`, `T4.1`, `T5.2`, `T6.1`)** | S5.2, S6.2 | **COMPLETED LOCALLY (`61 passed` pytest); empirical district data external** | M2.2, External Data | 3–4 dev days |

---

## 2. Detailed Milestone Specifications & Acceptance Criteria

### Milestone M2.1 — Service-Class Redundancy, Edge-Weight Math & Cyclic Determinism
- **Targeted Code Changes (`app/core/graph_engine.py`, `js/app.js`, `app/database.py`, `app/migrations/`):**
  1. Infer/store `service_class` (`PWR`, `WTR`, `TEL`, `ACCESS`) per dependency edge from explicit edge metadata or upstream asset sector. Evaluate redundancy (`OR` gate) **strictly within the same `service_class`** (`AND` across distinct critical sectors). Losing 100% of electrical feeds blacks out/triggers battery backup even if potable water remains up.
  2. Activate edge `weight` (`0.1–1.0`): when secondary feed survives with weight $w_e < 1.0$, capacity bounds proportionally (`round(min(90.0, max(20.0, 100.0 * w_e)), 1)`) instead of a hardcoded flat `65%`. When multiple independent upstream sectors degrade (`degraded` utility + `disrupted` access), apply multiplicative or minimum-envelope degradation rather than stopping on the first `elif` branch.
  3. Replace in-place loop mutation inside `run_simulation()` with synchronous snapshot read -> next-state compute passes (`double-buffered`) so valid mutual feedback cycles (`PWR <-> WTR`) yield bit-identical results under any node insertion order.
  4. Persist `region` accurately in `db_log_simulation_run()` (`app/database.py:513-537`) so PostgreSQL/SQLite `simulation_logs` match the simulated corridor.
  5. Keep `js/app.js` client engine mathematically aligned (`<= 0.1` parity tolerance) for offline Tier 1 demo compatibility.
- **Verification Criteria (Synthetic) — EXECUTED & PASSED:**
  - `pytest -v` -> **40 passed, 1 deprecation warning** (specifically `test_m21_service_class_isolation_and_redundancy_rules`, `test_m21_edge_weight_modulation_and_access_localization`, `test_m21_double_buffered_permutation_invariance_and_long_cycle` across 15 random permutations + 36-node ring, `test_m21_simulation_logs_region_persistence`, and `test_m21_python_javascript_engine_parity` across 62 region/scenario/hour matrices).
  - Node syntax validation (`node --check js/app.js` and `node --check static/js/app.js`) passed (`exit 0`); both files verified byte-identical. *(Linux PostGIS `simulation_logs` & full container CI execution pending push/trigger when authorized.)*

### Milestone M2.2 — Unified Spatial Hazard Exposure & Polygon Geometry Correctness
- **Targeted Code Changes (`app/core/gis_ingestion.py`, `app/core/graph_engine.py`, `app/routers/simulation.py`, `js/app.js`):**
  1. Derive canonical flood inundation polygons and cyclone wind/surge swaths shared across backend and `js/app.js` `updateHazardOverlay()`—eliminating visual-vs-model drift (`S1.2`). Add polygon point-in-polygon + geodesic radius intersection (Python engine + optional PostGIS `ST_Intersects` query against `imported_features`) paired with explicit hazard fragility curves (`flood_depth_m >= threshold`, `wind_kmph >= threshold`). Preserve `[DEMO]` scenario shock compatibility via explicit scenario metadata or matched spatial zones so existing demonstrations remain coherent.
  2. Enforce valid GeoJSON ring closure, non-self-intersection (`ST_IsValid` on PostGIS + lightweight planar check in pure Python for SQLite mode), and representative interior point (`ST_PointOnSurface` / bounding-box-constrained interior point) in `_centroid_from_geometry()`.
- **Verification Criteria (Synthetic) — EXECUTED & PASSED (Local + Parity):**
  - `pytest -v` -> **45 passed** (`test_m22_polygon_boundary_interior_exterior_holes_and_overlap`, `test_m22_polygon_validation_self_intersection_rings_and_crs`, `test_m22_concave_polygon_point_on_surface_inside`, `test_m22_exposure_only_vs_custom_geojson_and_cyclone_radii`, `test_m22_postgis_sql_contract_and_optional_live_equivalence`, plus `70`-matrix Python/JS exposure+cascade parity).
  - Live PostgreSQL/PostGIS `ST_Intersects` / `ST_Distance::geography` equivalence assertion is wired via `TEST_POSTGIS_URL`/`DATABASE_URL` and awaits execution on a live PostGIS host (Windows lacks local Postgres/Docker).

### Milestone M2.3 — Closed-Loop Recovery Uplift & Precedence-Aware Makespan
- **Targeted Code Changes (`app/core/graph_engine.py`, `app/core/optimizer.py`, `app/schemas.py`, `app/routers/optimizer.py`, `app/routers/export.py`, `js/app.js`):**
  1. Captured `last_run_params` (`simulation_context`) on `CascadeSimulationEngine` and fixed `access_blocked_by` propagation for initially shocked assets (`trn-3` -> `pwr-1`).
  2. Implemented `RecoveryOptimizer._run_closed_loop_uplift()` on an isolated `CascadeSimulationEngine` instance per strategy, outputting disjoint `baseline_resilience_pct`, `post_repair_resilience_pct`, `net_resilience_gain_pct`, `direct_resilience_gain_pct`, `indirect_resilience_gain_pct`, and `indirectly_restored_services_count` across all 4 strategies without double-counting.
  3. Added discrete precedence + crew/fleet resource-pool scheduler (`_schedule_feasible_tasks`, mirrored in OR-Tools `start_hr`/`big_m` MIP constraints and `js/app.js` `scheduleFeasibleTasksJS`) producing exact `(scheduled_start_hr, scheduled_finish_hr)` timelines and honest `makespan_hours`.
  4. Added `optimization_status` (`OPTIMAL` / `FEASIBLE_APPROXIMATE` / `HEURISTIC_ALLOCATED` / `INFEASIBLE_UNDER_CONSTRAINTS` / `NOMINAL_NO_REPAIRS_NEEDED`), `is_mathematically_optimal`, explicit suboptimal heuristic labels, and per-action `downstream_services` explanations.
- **Verification Criteria (Synthetic) — EXECUTED & PASSED (Local + Parity):**
  - `pytest -v` -> **50 passed** (`test_m23_bhimavaram_cyclone_cat4_closed_loop_uplift`, `test_m23_bridge_precedence_schedule_and_shift_horizon`, `test_m23_infeasible_zero_repair_and_api_schema_compatibility`, `test_m23_heuristic_honesty_and_solver_benchmark`, and `test_m23_python_javascript_optimizer_parity`), plus `node --check` on `js/app.js` and `static/js/app.js`.
  - Live `SCIP`/`CBC` vs greedy heuristic gap comparison (`test_m23_heuristic_honesty_and_solver_benchmark`) is wired to execute automatically when `ORTOOLS_AVAILABLE=True` on Linux (blocked locally on Windows by `[WinError 4551]`).

### Milestone M2.4 — Bounded Sensitivity & Parameter Uncertainty Analysis
- **Targeted Code Changes (`app/core/sensitivity.py`, `app/core/optimizer.py`, `app/schemas.py`, `app/routers/simulation.py`, `index.html`, `js/app.js`):**
  1. Created `PARAMETER_UNCERTAINTY_REGISTER` classifying 9 sweepable parameters and 3 unknown physical fragility parameters (`flood_depth_fragility_curves`, `wind_gust_fragility_thresholds`, `inter_asset_travel_time_matrix`) across `observed_or_external`, `synthetic_assumption`, and `unknown`.
  2. Implemented end-to-end bounded OAT + deterministic seeded multi-parameter sampling (`run_bounded_sensitivity_analysis`) propagating perturbations through spatial exposure -> double-buffered cascade -> recovery optimizer, computing resilience/makespan envelopes, parameter impact rankings, action selection frequencies, stability indices, rank volatilities, and infeasible counts under `MAX_ALLOWED_SCENARIOS = 80`.
  3. Added RBAC-protected `POST /api/v1/simulation/sensitivity` & `GET /api/v1/simulation/uncertainty-register`, plus Impact Analytics UI tornado chart, robustness tables, and synced `js/app.js` / `static/` client fallback.
- **Verification Criteria (Synthetic) — EXECUTED & PASSED (Local + Parity):**
  - `pytest tests/test_digitwin.py -v` -> **57 passed** (`test_m24_uncertainty_register_and_zero_uncertainty_identity`, `test_m24_invalid_bounds_and_computational_cap_rejection`, `test_m24_monotonicity_cascade_spatial_and_seeded_reproducibility`, `test_m24_recommendation_robustness_and_python_javascript_sensitivity_parity`, `test_m24_irregular_concave_polygon_hole_and_multipolygon_parity`), plus `node --check` and byte-identical `static/` mirrors.

### Milestone M2.5 — GIS-to-Twin Workspace Activation, Agency ETL & Historical Replay Harness
- **Delivered Implementation (`app/core/gis_workspace.py`, `scripts/prepare_ap_gis.py`, `app/core/counterfactuals.py`, `app/core/historical_replay.py`, `scripts/validate_historical.py`, `docs/apsdma/templates/historical_event_schema.json`, `main.py`):**
  1. `POST /api/v1/gis/datasets/{dataset_id}/simulate` (`T3.2`): Converts validated imported GeoJSON/CSV layers into isolated digital twin graphs using explicit dependency edges (or opt-in tagged proximity inference via PostGIS `ST_DWithin::geography` / Python Haversine), optional calibrated flood-depth/wind fragility survival rules when agency thresholds are supplied, and dataset provenance propagation into CSV/HTML exports.
  2. `scripts/prepare_ap_gis.py` (`T3.3`): Agency CSV/GeoJSON preprocessing CLI with sector/geometry normalization and strict `EPSG:4326` schema validation.
  3. `app/core/counterfactuals.py` & `POST /api/v1/optimizer/counterfactuals` (`T4.1`): Leave-one-out single-node fragility ranking plus marginal `+1 resource` / `+4h shift` solver sensitivity, mirrored in `js/app.js` / `index.html`.
  4. `/api/health/live` & `/api/health/ready` (`T5.2`): Fail-closed Kubernetes/reverse-proxy probes returning sanitized status booleans (`200`/`503`).
  5. `scripts/validate_historical.py` (`T6.1`/`T4.2`): Retrospective replay comparator scoring exact `(asset_id, time_hour)` state agreement, binary disruption confusion matrix (`TP`/`FP`/`TN`/`FN`, Precision, Recall, F1), false-positive/false-negative cascades, and MTTR MAE without fabricating historical accuracy claims.
- **Verification Criteria (Synthetic) — EXECUTED & PASSED:**
  - `pytest tests/test_digitwin.py -v` -> **`61 passed`** locally on Windows (including `test_m25_gis_workspace_simulation_provenance_and_fragility`, `test_m25_agency_etl_cli_and_historical_replay_harness`, `test_t41_counterfactual_bottleneck_and_marginal_resource_advisor`, and `test_t52_health_liveness_and_readiness_fail_closed_probes`). Empirical district calibration remains gated on external APSDMA/IMD/CWC/line-department datasets.

---

## 3. Sequence & External Dependency Boundaries

```mermaid
flowchart LR
    M21["M2.1: Double-Buffered Cascade,<br/>Service-Class OR/AND & Edge Weights"] --> M22["M2.2: Spatial Polygon/Wind Exposure<br/>& ST_IsValid / ST_PointOnSurface"]
    M21 --> M23["M2.3: Closed-Loop Net Uplift,<br/>Precedence Makespan & CBC Gap"]
    M21 --> M24["M2.4: Deterministic +/-20%<br/>Sensitivity & SPOF Ranking"]
    M23 --> M24
    M22 --> M25["M2.5: GIS Workspace Coupling &<br/>Historical Replay CLI"]
    EXT1["External Blockers:<br/>Sanitized AP GIS + Topology Matrix<br/>+ 1-2 Past Cyclone/Flood Logs<br/>+ Utility Domain Sign-Off"] -.-> M25
```

### Summary of Remaining External Blockers (Outside Codebase Control)
1. **Departmental Geospatial & Plinth Inventories (`Requires external district data`):** No authorized APTRANSCO/EPDCL, Municipal/RWS&S, Health, DoT/BSNL, R&B, or CWC/IMD GIS layers have been supplied yet.
2. **True Multi-Sector Dependency Topology & Feeder Share (`Requires domain expert validation`):** Whether a specific hospital or pumping station truly has partial N-1 backup vs zero bypass requires line-department review.
3. **Historical Event Timeline Logs & DEOC Fleet Quotas (`Requires external district data`):** Real-world predictive validation and empirical calibration remain impossible until sanitized historical outage logs are provided under APSDMA coordination.

*(No major Phase 2 code changes begin until this scientific audit, data specification, and milestone roadmap are reviewed and approved.)*
