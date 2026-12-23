# DIGITWIN – Phase 2 Scientific & Engineering Audit

**Branch:** `feat/apsdma-phase2-scientific-validation` (branched cleanly from verified Phase 1B commit `6ce7e84`)  
**Scope:** Evidence-based scientific, geospatial, and operations-research audit of the current codebase prior to Phase 2 implementation.  
**Honesty & AI Boundary:** DIGITWIN contains **zero AI or machine learning models**. All current calculations are deterministic graph traversal, discrete rule evaluation, and Mixed-Integer Linear Programming (`OR-Tools SCIP/CBC`) or constraint-symmetric heuristic sorting. Real-world predictive accuracy for Andhra Pradesh is **unvalidated**.

---

## Classification Legend (Standardized Across All Findings)
- **Verified working** — Directly proven by code inspection and automated/empirical execution in this codebase.
- **Partially implemented** — Present in simplified, decoupled, or incomplete form requiring Phase 2 engineering refinement.
- **Not implemented** — Absent from current runtime code and tests.
- **Requires external district data** — Cannot be validated or populated authentically without sanitized APSDMA/line-department records.
- **Requires domain expert validation** — Engineering logic or threshold choices require sign-off from APTRANSCO/RWS&S/Health/R&B/APSDMA specialists.

---

## 1. Executive Summary of Findings

| Audit Dimension | Status Summary (Updated Post-M2.4) | Primary Code Evidence |
| :--- | :--- | :--- |
| **1. Hazard-to-Asset Spatial Intersection** | **Linux-verified (M2.2 spatial exposure engine, Run `50235465214`)** — `ST_Intersects` & `ST_Distance::geography` (`PostGIS 3.4.3`) verified against Python ray-casting/Haversine (`62.476 m` max WGS84-vs-sphere delta, `0` threshold flips across `8/12/20 km`), synced 1:1 with Leaflet overlays; **Requires external district data** for plinth heights & depth/wind fragility curves | `app/core/spatial_hazard.py`, `js/app.js` |
| **2. Infrastructure Dependency Graph & Cascades** | **Linux-verified (M2.1 core)** — double-buffered passes, per-service-class (`PWR`/`WTR`/`TEL`/`ACCESS`) rules via `CascadeModelConfig`, valid cycle preservation / **Requires domain expert validation** for feeder `AND`/`OR` overrides | `app/core/graph_engine.py`, `js/app.js` |
| **3. Edge Capacity & Weight Influence** | **Linux-verified (M2.1)** — edge `weight` (`0.0–1.0`) drives single-feed retention $1 - w_e(1-a_u)$ & weighted redundant ceiling $\max_e(w_e a_u)$ | `app/core/graph_engine.py`, `js/app.js` |
| **4. Recovery Optimizer & Resilience Uplift** | **Linux-verified (M2.3, Run `50235465214`)** — verified with live **`SCIP 10.0.0`** and **`Cbc 2.10.12`** across 7 benchmarks (`SCIP == CBC`, strictly beating heuristic on 5/7 cases), precedence makespan (`0->8->14h`), closed-loop uplift (`direct + indirect`), and strict fail-closed rejection | `app/core/optimizer.py`, `scripts/verify_phase2_linux.py`, `js/app.js` |
| **5. Geometry Preservation & Spatial Queries** | **Linux-verified (M2.2, PostGIS `3.4.3`)** — `ST_IsValid`, ring closure & self-intersection rejection (`422`), concave `ST_PointOnSurface` strictly inside polygon, PostGIS spatial queries verified live (`gis_datasets` workspace coupling scoped M2.5) | `app/core/spatial_hazard.py`, `app/core/gis_ingestion.py`, `app/database.py` |
| **6. Assumptions, Calibration, Uncertainty & Sensitivity** | **Linux-verified (M2.4, Run `51281539311`) + M2.5/T6.1 replay & T4.1 counterfactual tools added** — bounded OAT (`±20%`), seeded ensembles, leave-one-out bottleneck + marginal resource counterfactuals (`T4.1`), retrospective replay comparator (`scripts/validate_historical.py`) / **Requires external district data** & **domain expert validation** | `app/core/sensitivity.py`, `app/core/counterfactuals.py`, `app/core/historical_replay.py`, `js/app.js` |
| **7. Reproducibility & Output Explainability** | **Linux-verified (`57/57` unique tests in Run `51281539311`) + `61` local passing tests incl. M2.5/T4.1/T5.2** — deterministic seeded sensitivity, explicit provenance separation (`dataset_id` workspace & exports), full Python/JS parity | `app/core/graph_engine.py`, `app/core/optimizer.py`, `app/core/gis_workspace.py`, `js/app.js` |

### M2.1–M2.5 Audit Remediation Summary
- **Resolved:** `S1.1`, `S1.2`, `S2.2`, `S2.3`, `S3.1`, `S4.2`, `S4.3`, `S5.2` (`db_load_gis_workspace`, `POST /api/v1/gis/datasets/{dataset_id}/simulate`, `ST_DWithin::geography`), `S6.2` (parameter uncertainty register + bounded OAT/seeded sensitivity + historical validation replay CLI `scripts/validate_historical.py`), and `S7.2`. Live Ubuntu `SCIP 10.0.0`, `Cbc 2.10.12`, `PostGIS 3.4.3`, and `57/57` CI parity for M2.1–M2.4 passed in run `51281539311` (`docs/apsdma/PHASE2_LINUX_VERIFICATION.md`).
- **Remaining External Blockers:** Live APSDMA/APTRANSCO/RWS&S/Health/IMD/CWC GIS & historical outage datasets (`S1.3`, `S6.1`, real-world empirical calibration — see `docs/apsdma/M25_DATA_ACQUISITION_AND_CALIBRATION_REPORT.md`) and Ubuntu CI verification of the newly added `M2.5`/`T4.1`/`T5.2` additions (`61` total tests).

---

## 2. Detailed Evaluation Across All 7 Engineering Dimensions

### 2.1 Hazard-to-Asset Spatial Intersection Accuracy (Flood & Cyclone)

- **Finding S1.1 — Spatial hazard footprints on the map are disconnected from simulated asset shocks (`Partially implemented`):**  
  Both `resolve_scenario_disruptions()` (`app/core/graph_engine.py:28-86`) and `getLocalScenarioShocks()` (`js/app.js:761-815`) select initially damaged assets from static hardcoded ID lists (e.g., Bhimavaram flood `["pwr-1", "wtr-1", "wtr-5"]`; cyclone `cat4` `surge >= 18.0` adding `pwr-5`, `wtr-3`), rather than running spatial intersection against hazard polygons/surge rasters.
- **Finding S1.2 — Quantified spatial mismatch between rendered Leaflet overlays and simulated shocks (`Partially implemented`):**  
  Direct geometric containment and geodesic haversine verification against `SEED_ASSETS` and `js/app.js:661-700` shows systematic disagreement:
  - **Flood (Bhimavaram):** Leaflet flood polygon contains `['pwr-1', 'trn-3', 'wtr-1', 'wtr-2', 'wtr-5']` (5 assets), yet `trn-3` and `wtr-2` receive zero direct flood shock.
  - **Flood (Palakollu):** Leaflet flood polygon contains 6 of 10 seeded assets (`['med-pk-1', 'pwr-pk-1', 'tel-pk-1', 'trn-pk-1', 'trn-pk-2', 'wtr-pk-1']`), yet only `['pwr-pk-1', 'wtr-pk-1']` are disrupted directly.
  - **Cyclone `cat4` at `surge = 12 km` (Bhimavaram):** Leaflet renders circles centered at `(16.515, 81.535)` with `radiusMeters = surgeKm * 280` (`3360 m`), an arbitrary visual scaling factor (`* 280`) rather than a 12 km inundation polygon or coastal elevation contour. Seven assets sit inside that circle (`med-1`, `pwr-2`, `tel-1`, `tel-4`, `trn-1`, `trn-4`, `wtr-4`), while shocked `trn-3` (`16.575, 81.505`) lies outside it. At `surge = 20 km` (`5600 m`), both `pwr-5` and `trn-3` remain outside the circle yet receive `Deep Storm Surge Substation Flooding` / surge shocks.
- **Finding S1.3 — No elevation, flood-depth fragility, or wind-gust vulnerability functions (`Not implemented` / `Requires external district data` / `Requires domain expert validation`):**  
  Assets lack plinth height (`m`), terrain elevation (`DEM`), structural wind rating (`km/h`), and flood depth-damage curves. Physical fragility thresholds require CWC/IMD/INCOIS hazard layers and utility engineer validation.

### 2.2 Infrastructure Dependency Graph & Cascading Failure Calculations

- **Finding S2.1 — Directed multi-sector network, DAG validation, and access-edge separation (`Verified working`):**  
  `CascadeSimulationEngine` (`app/core/graph_engine.py:88-353`) models all 32 seeded assets (`22` Bhimavaram + `30` edges, `10` Palakollu + `12` edges) with zero dangling edges, zero cross-region edges, and `is_access_edge()` (`app/core/graph_engine.py:19-25`) cleanly separating utility feeders from physical road/crew/ambulance access edges (`trn-3 -> pwr-1`, `trn-3 -> trn-4`, `trn-pk-2 -> med-pk-1`).
- **Finding S2.2 — Cross-sector OR redundancy flaw triggers false resilience (`Partially implemented`):**  
  Line 197 (`has_redundancy = len(utility_preds) > 1 and len(operational_util) > 0`, mirrored in `js/app.js:908`) treats **any** two non-access incoming edges—regardless of sector—as redundant substitutes. Empirical verification of seeded graphs proves concrete physical anomalies:
  - In **Bhimavaram Cyclone `cat4` (`T+0h`)**, `med-1` depends on `[('pwr-2', PWR), ('pwr-4', PWR), ('wtr-4', WTR), ('tel-4', TEL)]`. When `pwr-2` fails, `pwr-4` (`Solar/BESS Microgrid Hub`) is operational, which legitimately justifies secondary power, **however** the same rule would keep `med-1` at `65%` `"operating on secondary supply"` even if **both** `pwr-2` and `pwr-4` were blacked out (100% power loss) as long as `wtr-4` (clean water!) remained operational—because water pipes cannot supply electricity.
  - Worse, in **Palakollu Flood (`T+0h`)**, `wtr-pk-2` (`Reservoir Storage`) depends on `[('pwr-pk-2', PWR, Pump Power), ('wtr-pk-1', WTR, Treated Water Line)]`. Because `wtr-pk-1` fails while `pwr-pk-2` stays up, the model keeps `wtr-pk-2` at `65%` (`"operating on secondary supply"`), implicitly assuming a power substation can substitute for treated water inflow. Similarly, `med-pk-2` (`Community Health Center`) loses water (`wtr-pk-1`) yet stays at `65%` `"secondary supply"` solely because electrical feed `pwr-pk-2` is operational.
  - **Root cause:** Redundancy (`OR` logic) must be evaluated **per prerequisite service class** (`PWR`, `WTR`, `TEL` — `AND` across essential sectors, `OR` within same-sector redundant feeders). **Requires domain expert validation** for hospital/WTP emergency autonomy rules.
- **Finding S2.3 — Hardcoded fixed capacity tiers (`65% / 50% / 75% / 80% / 85% / 0%`) and non-accumulating multi-sector penalties (`Partially implemented`):**  
  `app/core/graph_engine.py:206-261` enters only one `if/elif` branch per node (`elif degraded_util` and `elif disrupted_access` are skipped whenever any higher branch matches), ignoring simultaneous upstream disruptions or access restrictions on already-degraded facilities (`med-1` loses both power redundancy and degraded water/telemetry but stops updating after the first branch).

### 2.3 Influence of Edge Capacity & Weight on Propagation

- **Finding S3.1 — Edge `weight` (`0.6–1.0`) has zero mathematical effect on cascade simulation (`Not implemented`):**  
  Both `app/database.py` / `app/seed_data.py:578-621` (`weight` between `0.6` and `1.0`) and `app/core/graph_engine.py:109-111` store `weight` on `DiGraph` edges, **yet zero cascade equations reference edge `weight`** anywhere in `app/core/graph_engine.py:161-263` or `js/app.js:874-953`. Losing a `weight=1.0` HVDC intertie or `weight=0.7` auxiliary feeder produces identical discrete outcomes when counted in `len(utility_preds)` / `disrupted_util`. There is also no MW/MLD/Mbps physical flow-conservation or capacity threshold check.

### 2.4 Recovery Optimizer Correctness & Network-Wide Resilience Improvement

- **Finding S4.1 — OR-Tools MIP & constraint-symmetric heuristic bounds (`Verified working`):**  
  Live Linux CI run `50124532557` verified OR-Tools native `CBC` (`OPTIMAL`, knapsack optimum `100.0`) and application MIP (`Google OR-Tools MIP Solver (SCIP/CBC Branch & Bound)`). Multi-resource limits (`teams`, `techs`, `vehicles`, `heavy`, `pumps`, `generators`), `max_shift_hours`, and `x[i] <= x[blocker]` road-access precedence constraints prevent over-allocation (`Verified working`). On Windows local runtime (`[WinError 4551]`), the greedy heuristic fallback enforces identical bounds (`Verified working`).
- **Finding S4.2 — Optimizer `projected_resilience_gain` severely under-reports true cascading recovery uplift (`Partially implemented`):**  
  In `app/core/optimizer.py:412-415`, `projected_resilience_gain` sums only `criticality * (lost_capacity_pct / 100.0)` over directly repaired assets `feasible`. Empirical check on **Bhimavaram Cyclone `cat4` (`T+0h`)** proves the gap:
  - Baseline resilience = **`66.8%`** (`5` operational, `14` at-risk/degraded, `3` disrupted).
  - Optimizer selects feasible repairs `['trn-3', 'pwr-2', 'pwr-1', 'tel-1', 'wtr-1']` (which clears every root shock and access blocker) and reports `projected_resilience_gain = '+16.2%'` (implying `83.0%`).
  - Actually re-running `CascadeSimulationEngine.run_simulation(..., repaired_ids=feas_ids)` restores resilience to **`100.0%`** (**`+33.2%` net system uplift**, more than double the `+16.2%` reported). This distortion makes `bottleneck_cascade` appear less effective relative to `life_safety` than it actually is.
- **Finding S4.3 — Simplified scheduling & static repair times (`Partially implemented` / `Requires domain expert validation`):**  
  Estimated makespan (`max(item["repair_time_hrs"])` at `app/core/optimizer.py:365`) assumes full parallel execution without sequencing a crew across two sequential jobs or delaying work downstream of an access-blocking bridge repair (`trn-3` takes `8h`, yet repairing `pwr-1` behind `trn-3` still counts `max(8, 6) = 8h` rather than `8 + 6 = 14h`). Travel times between coordinates are not modeled.

### 2.5 Geographic Geometry Preservation & Spatial Query Correctness

- **Finding S5.1 — Full GeoJSON shape preservation in PostgreSQL/PostGIS (`Verified working`):**  
  After commit `6e34645`, `db_save_gis_dataset()` (`app/database.py:725-760`) writes native PostGIS geometries via `ST_SetSRID(ST_GeomFromGeoJSON(?), 4326)` and CI Run `50124532557` verified both `ST_Point` and `ST_Polygon` (SRID `4326`) persisted in `imported_features.geom`, alongside `geojson_geometry` JSON text.
- **Finding S5.2 — Spatial centroid flattening, polygon self-intersection checks, and active PostGIS spatial queries (`Partially implemented` / `Not implemented`):**  
  - `_centroid_from_geometry()` (`app/core/gis_ingestion.py:42-63`) computes an **unweighted vertex average** (for uneven polygon vertices or concave/L-shaped mandals, arithmetic vertex mean can fall outside the true polygon interior and mismatches PostGIS `ST_PointOnSurface` / area-weighted centroid).
  - Topology geometry validity (`ST_IsValid`, ring closure, self-intersection check on polygons/lines) is not checked at ingestion (`Not implemented`), nor are `ST_Intersects`, `ST_DWithin`, or spatial region onboarding executed at runtime (`Not implemented` — imported GIS layers remain isolated from simulation graphs).

### 2.6 Model Assumptions, Calibration, Uncertainty & Sensitivity Analysis

- **Finding S6.1 — Fixed hourly backup countdown and missing physical dynamics (`Partially implemented` / `Requires domain expert validation`):**  
  Backup exhaustion uses linear wall-clock countdown `max(0, backup_cap_hours - clamped_hour)` (`app/core/graph_engine.py:193`), assuming backup generators start draining uniformly from `T+0h` regardless of when upstream failure occurred or whether partial load (`65%` redundant / bypass) changes burn rate, and ignores fuel resupply logistics.
- **Finding S6.2 — Zero uncertainty bounds, parameter sensitivity, or empirical calibration (`Not implemented` / `Requires external district data`):**  
  All `32` assets use synthetic `[DEMO]` integers (`criticality`, `backup_cap_hours`, `repair_time_hrs`, `repair_cost`) with zero stochastic intervals, Monte Carlo / deterministic `±%` tolerance bands, or historical event goodness-of-fit metrics (`Requires external district data` + `Requires domain expert validation`).

### 2.7 Reproducibility & Explainability of Outputs

- **Finding S7.1 — Deterministic baseline execution & per-asset explanation (`Verified working`):**  
  For seeded DAG regions (`bhimavaram`, `palakollu`), identical `(scenario_id, region, time_hour, cyclone_severity, surge_radius_km, manual_fault_ids, repaired_ids)` inputs yield bit-identical resilience scores, failure reasons (`failure_reason`), dependency traces (`dependency_chain`, `access_blocked_by`), and optimization rationales (`priority_rationale`), and audit rows log execution parameters.
- **Finding S7.2 — Potential node-order dependence on cyclic graphs & `simulation_logs` region persistence (`Partially implemented`):**  
  In `app/core/graph_engine.py:165-262`, the fixed-point propagation loop mutates node states **in-place** while iterating `for node in self.graph.nodes` (`244: elif degraded_util` reads state possibly already updated earlier in the same iteration). On acyclic graphs (`is_dag=True`) without priority conflicts, outcomes converge uniquely; however, on arbitrary feedback cycles with multi-sector `degraded` vs `at_risk` interactions or differing `dict` insertion order, synchronous (double-buffered) state updates per pass are strictly required for insertion-order-independent determinism. Also note `db_log_simulation_run()` (`app/database.py:524-530`) omits the `region` column from `INSERT INTO simulation_logs`, causing all historical runs in PostgreSQL/SQLite to log default `'bhimavaram'` even when executing `'palakollu'`.
