# DIGITWIN – Final Scientific & Engineering Validation Report

**Branch:** `feat/apsdma-phase2-scientific-validation`  
**Scope:** Mathematical model, spatial geometry, operations research solver optimality, sensitivity bounds, and scientific truth boundaries (`M2.1`–`M2.5`, `T4.1`, `T6.1`).

---

## 1. Mathematical & Engineering Formulations

### 1.1 Cascade Propagation Model (`M2.1`, `app/core/graph_engine.py`, `js/app.js`)
- **Graph Representation:** Directed infrastructure graph $G=(V,E)$ permitting legitimate engineering feedback loops (e.g., power substation ↔ water cooling loop).
- **Double-Buffered Synchronous Passes:** Inside fixed-point convergence (`max_iterations = 30`), iteration $k+1$ computes every node's candidate state purely from iteration $k$ snapshot states, ensuring exact insertion-order invariance verified across random graph permutations and 36-node cyclic topologies (`test_m21_double_buffered_permutation_invariance_and_long_cycle`).
- **Per-Service-Class Redundancy Semantics:** Incoming edges are partitioned by `service_class` (`PWR`, `WTR`, `TEL`, `ACCESS`).
  - Within an essential utility class $c$, redundant parallel feeders operate under bounded weighted `OR` continuity: if at least one feeder $e=(u,v)$ remains above blackout threshold, class retention is $\max_{e \in E_v^c} (w_e \cdot a_u)$, where $a_u \in [0,1]$ is upstream normalized capacity and $w_e \in [0,1]$ is edge strength.
  - Across distinct essential classes (`PWR` $\land$ `WTR` $\land$ `TEL`), failures combine multiplicatively (losing power cannot be masked by functioning water pipes).
  - Road/logistics edges (`ACCESS`) localize access impairment without cascading phantom blackouts across unrelated feeders.
- **Weighted Resilience Score:**
  $$R(S) = 100 \cdot \frac{\sum_{v \in V} \text{crit}_v \cdot a_v(S)}{\sum_{v \in V} \text{crit}_v}$$

### 1.2 Spatial Hazard Exposure (`M2.2`, `app/core/spatial_hazard.py`, `app/database.py`)
- **EPSG:4326 Canonical Geometries:** Flood overlays and cyclone tracks/radii are defined identically in backend Python, PostGIS SQL, and frontend Leaflet maps (`/api/v1/simulation/hazard-zones`).
- **Live PostGIS vs. Pure-Python Parity (`PostGIS 3.4.3`, Run `51284034279`):**
  - Flood ray-casting matches PostgreSQL `ST_Intersects` identically across all 22 Bhimavaram assets (`['pwr-1', 'wtr-1', 'wtr-5']`).
  - Spherical Haversine (`R = 6371 km`) vs. ellipsoidal `PostGIS ::geography` geodesic distance exhibits a maximum difference of **`62.476 m`** (`<= 0.6%` WGS84 meridional tolerance) with **zero hazard classification flips** at `8 km`, `12 km`, and `20 km` cyclone radii.
  - Polygon validation rejects unclosed rings, self-intersections, and invalid CRS (`HTTP 422`); interior representative points use `ST_PointOnSurface`-equivalent interior scanlines strictly inside concave shapes.
- **Exposure vs. Physical Fragility Boundary:** Where plinth height (`plinth_elevation_m`), inundation depth (`depth_m`), or structural wind rating (`wind_design_kmph`) are absent, DIGITWIN classifies exposed assets honestly (`exposure_only`) rather than inventing fake damage curves. When both hazard intensity and asset thresholds exist (`evaluate_physical_fragility_if_supplied`), calibrated structural survival overrides raw polygon exposure cleanly (`M2.5`).

### 1.3 Recovery Optimizer & Closed-Loop Uplift (`M2.3`, `app/core/optimizer.py`)
- **True Network Uplift:** Every recovery candidate set $S_{\text{rep}}$ is re-simulated through an isolated `CascadeSimulationEngine` to partition disjoint net system uplift:
  $$\Delta R_{\text{net}} = \Delta R_{\text{direct}} + \Delta R_{\text{indirect}}$$
- **Precedence-Constrained MIP Formulation & Native Linux Solvers:**
  - Verified live on Ubuntu 24.04 (`ortools 9.15.6755`) using both **`SCIP 10.0.0 [LP solver: SoPlex 8.0.0]`** and **`Cbc 2.10.12`**:
    - Identical knapsack trap optimal objective (`100.0`, `[0, 1, 1]` vs greedy `61.0`).
    - Exact `SCIP == CBC` parity across 7 benchmark scenarios (`bhm_flood_default`, `bhm_cyc12_default`, `bhm_cyc20_default`, `bhm_cyc20_tight12h`, `bhm_cyc20_2teams`, `pk_flood_default`, `synthetic_knapsack_trap`).
    - **MIP strictly beats the greedy heuristic on `5` of `7` benchmark scenarios** (e.g., `bhm_cyc20_default`: MIP objective `1826.0`, `+25.9%` net uplift vs greedy `1393.0`, `+17.6%`; `bhm_cyc20_tight12h`: `+9.4%` in `5h` vs greedy `+4.7%` in `8h`).
  - Road/bridge repair precedence (`trn-3` `[0h–8h]` -> `pwr-1` `[8h–14h]`) is enforced both in MIP constraints (`start_hr[i] >= start_hr[j] + dur[j]`) and sequential resource-pool discrete scheduling (`makespan_hours`), and strict MIP mode refuses silent heuristic fallback (`RuntimeError`).

### 1.4 Bounded Sensitivity, Uncertainty & Counterfactuals (`M2.4`, `T4.1`, `T6.1`)
- **Parameter Provenance Register (`12` entries):** Separates `synthetic_assumption` parameters (criticality, edge weight, backup duration/burn rate, repair hours/cost/resources, surge reach, flood/cyclone spatial scaling) from `observed_or_external` (`resource_limits`) and `unknown` external physics (`flood_depth_fragility_curves`, `wind_gust_fragility_thresholds`, `inter_asset_travel_time_matrix`).
- **End-to-End Bounded Perturbation:** Every perturbed configuration executes the full spatial -> cascade -> optimizer pipeline under both SCIP and CBC (`scip_cbc_envelope_parity = true`, e.g., Bhimavaram Cyclone `cat4 12km T+6h`: `38.8%..55.3%`, `makespan 4h–6h`, `#1 driver: cyclone_surge_radius (8.6 pts)`), plus deterministic seeded ensemble sampling (`seed=42`, `flood T+4h 25 runs: 56.8%..66.8%`).
- **T4.1 Counterfactual Bottlenecks & Marginal Resource Advisor:** Evaluates leave-one-out single-node hardening value and `+1` crew/vehicle/heavy/pump/generator or `+4h` shift relaxation counterfactuals across `Python` and `JavaScript`.
- **T6.1 / T4.2 Historical Validation Replay Harness (`scripts/validate_historical.py`):** Evaluates state agreement (`%`), confusion matrix (`TP/FP/TN/FN`, Precision, Recall, F1), false-positive/negative cascades, and MTTR MAE (`hours`) cleanly against JSON outage timelines without guessing historical ground truth.

---

## 2. Explicit Scientific Limitations & AI Boundary
- **Zero AI/ML Models:** All outputs are deterministic graph simulation and mathematical optimization rules. No predictive ML accuracy is claimed.
- **Uncalibrated Seeded Parameters:** Synthetic `[DEMO]` assets require APTRANSCO/DISCOM/RWS&S/Health/R&B parameter sign-off before field guidance use.
- **Heuristic Fallback Under Windows App Control:** Windows environments blocking native OR-Tools DLLs (`[WinError 4551]`) execute the transparent greedy fallback (`HEURISTIC_ALLOCATED`), explicitly marked suboptimal in API and UI badges. Real MIP (`SCIP`/`CBC`) requires the Linux container.
