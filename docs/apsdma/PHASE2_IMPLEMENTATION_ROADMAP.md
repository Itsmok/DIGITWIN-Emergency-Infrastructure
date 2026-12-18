# DIGITWIN – Phase 2 Scientific Validation & Implementation Roadmap

**Branch:** `feat/apsdma-phase2-scientific-validation` (branched cleanly from verified Phase 1B commit `6ce7e84`)  
**Principle:** Deliver scientifically defensible improvements in small, testable milestones using **synthetic benchmark scenarios** before external government datasets arrive—without weakening Phase 1B CI/security guarantees or inventing unvalidated ML claims.

---

## 1. Milestone Plan & Engineering Scope (Prioritized by Scientific Impact)

| Milestone | Title | Fixes Audit Findings | Testable with Synthetic Data Today? | Depends On | Est. Effort |
| :--- | :--- | :--- | :---: | :--- | :---: |
| **M2.1** | **Deterministic Double-Buffered Cascade Engine & Service-Class Redundancy** | S2.2 (cross-sector OR flaw), S2.3 (multi-factor degradation), S3.1 (edge `weight` responsiveness), S7.2 (cyclic determinism & `simulation_logs.region` fix) | **COMPLETED & VERIFIED LOCALLY** (`40 passed` pytest incl. 62-matrix Python/JS parity) | Approval | 3–4 dev days |
| **M2.2** | **Spatial Polygon & Surge Exposure Coupling + Geometry Validity (`ST_IsValid` / `ST_PointOnSurface`)** | S1.1, S1.2 (hardcoded IDs vs Leaflet overlays), S5.2 (vertex-mean centroids & polygon intersection) | **COMPLETED & VERIFIED LOCALLY** (`45 passed` pytest incl. `70`-matrix JS parity; live Linux PostGIS SQL run pending CI push) | M2.1 | 4–5 dev days |
| **M2.3** | **Closed-Loop Recovery Uplift, Sequential Precedence Makespan & Heuristic Gap Check** | S4.2 (`+16.2%` vs `+33.2%` true uplift mismatch), S4.3 (bridge-before-facility makespan delay) | **Yes** (synthetic networks + Linux OR-Tools CBC CI check) | M2.1 | 3–4 dev days |
| **M2.4** | **Bounded Sensitivity & Parameter Uncertainty Envelope (`±20%` Perturbation)** | S6.2 (zero uncertainty/sensitivity bounds) | **Yes** (deterministic perturbation sweeps across `T+0h..T+24h`) | M2.1, M2.3 | 2–3 dev days |
| **M2.5** | **GIS-to-Twin Workspace Activation & Pre-Validation Historical Replay CLI** | S5.2 (imported GIS layers isolated from twin), S6.2 (empirical validation readiness) | **Partially** (replay CLI testable on synthetic JSON; empirical calibration **blocked on district data**) | M2.2, External Data | 3–4 dev days |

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
- **Targeted Code Changes (`app/core/optimizer.py`, `app/schemas.py`):**
  1. Re-run `CascadeSimulationEngine` cleanly with `repaired_ids = selected_feasible_ids` per strategy (`bottleneck_cascade`, `life_safety`, `rapid_feasibility`, `balanced`) to compute **exact network-wide net resilience gain (`net_resilience_gain_pct`)** separately from direct repaired asset weight gain (`direct_resilience_gain_pct`), resolving the `+16.2%` vs `+33.2%` reporting distortion (`S4.2`).
  2. Incorporate access-blocker sequential precedence into makespan (`estimated_total_hours = max(task_finish_hr)` where `finish(i) = repair_time(i) + max(finish(b) for b in blockers(i))`) while keeping optimization deterministic.
  3. Extend CI verification on Linux to compare greedy heuristic vs OR-Tools `CBC` solution quality (`optimality_gap_pct` diagnostic logged on synthetic benchmark test).
- **Verification Criteria (Synthetic):**
  - Unit tests assert `net_resilience_gain_pct == round(res_after - res_before, 1)` across all 4 strategies and precedence-adjusted makespan satisfies `finish(pwr-1) >= repair(trn-3) + repair(pwr-1)`.

### Milestone M2.4 — Uncertainty & Deterministic Parameter Sensitivity Analysis
- **Targeted Code Changes (`app/core/graph_engine.py`, `app/routers/simulation.py`, `js/app.js`):**
  1. Add optional `/api/v1/simulation/sensitivity` (or `include_sensitivity=true` flag) performing deterministic parameter sweeps (`-20%`, `nominal`, `+20%`) over synthetic `backup_cap_hours` and repair restoration latency, producing bounded confidence envelopes (`best_case_resilience`, `nominal_resilience`, `conservative_resilience`) and ranking top-3 single-point-of-failure nodes by resilience drop (`ΔR`).
  2. Explicitly label all outputs in API responses, UI charts, and HTML/CSV exports as **Sensitivity Analysis Under Model Assumptions (Not Probabilistic Weather Forecasts)**.
- **Verification Criteria (Synthetic):**
  - Automated invariant checks verify `conservative_resilience <= nominal_resilience <= best_case_resilience` across all `T+0h..T+24h` steps and all scenarios.

### Milestone M2.5 — Historical Validation Replay Harness (Gated on District Data)
- **Deliverables (`scripts/validate_historical.py`, schema JSON template):**
  1. Build a standalone replay comparator consuming sanitized historical outage JSON (timestamped asset ground truth) vs DIGITWIN simulated trajectory and reporting asset-level state agreement, false-positive/false-negative cascades, and MTTR error—without pre-populating or guessing historical outcomes.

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
