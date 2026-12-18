# DIGITWIN – Simulation & Optimization Mathematical Methodology

> **Transparency Principle:** Every equation below corresponds directly to implemented logic in `app/core/graph_engine.py`, `app/core/optimizer.py`, and `js/app.js`. Observed engineering constructs, configurable assumptions, heuristics, and synthetic parameters are explicitly separated. Real-world predictive accuracy remains **unvalidated** pending historical district calibration.

---

## 1. Epistemological Classification

| Component | Classification | Implementation Reference |
| :--- | :--- | :--- |
| Directed multi-sector dependency graph $G=(V,E)$ with legitimate feedback cycles | **Established Engineering Method** | NetworkX `DiGraph` with `validate_graph_integrity()` |
| Synchronous double-buffered fixed-point convergence | **Established Engineering Method** | Canonical `sorted(nodes)` pass loop (`max_iterations = max(30, \|V\|+5)`) |
| Mixed-Integer Linear Program (0–1 Multi-Knapsack + Precedence) | **Established Engineering Method** | `pywraplp.Solver.CreateSolver("SCIP" / "CBC")` in `app/core/optimizer.py` |
| Per-service-class aggregation (`PWR`, `WTR`, `TEL`, `ACCESS`) & edge-weight coupling ($w_e$) | **Configurable Synthetic Engineering Model (Requires Domain Validation)** | `CascadeModelConfig` in `app/core/graph_engine.py` |
| Linear hourly fuel/battery depletion (`backup_cap_hours - t`) & fixed reserve floor (`0.50`) | **Simplified Synthetic Assumption** | `clamped_hour` (`0..24h`) deterministic countdown |
| Greedy bridge-first fallback knapsack (`!ORTOOLS_AVAILABLE`) | **Heuristic Approximation** | Used transparently when native OR-Tools libraries are unavailable |
| Asset coordinates, criticality `1..5`, edge weights `0.6..1.0`, repair costs/durations | **Synthetic Demonstration Parameters** | `[DEMO]` seeded Bhimavaram (22) & Palakollu (10) datasets |
| Real-world predictive accuracy for Andhra Pradesh infrastructure | **Not Yet Validated** | Awaits historical calibration in Phase 4 / M2.5 |

---

## 2. Graph Representation & Cycle Safety
- **Nodes ($v \in V$):** Critical assets across `PWR`, `WTR`, `MED`, `TEL`, `TRN`, carrying `criticality` $w_v \in \{1..5\}$, onsite reserve autonomy `backup_cap_hours` $B_v \ge 0$, `repair_time_hrs` $d_v$, and `repair_cost` $c_v$.
- **Edges ($e=(u,v) \in E$) with Explicit Service Classes:**
  Every directed edge carries a continuous coupling weight $w_e \in [0.0, 1.0]$ and a normalized `service_class` $c(e) \in \{\text{PWR}, \text{WTR}, \text{TEL}, \text{ACCESS}, \text{UTILITY}\}$ resolved deterministically from explicit edge metadata, `ACCESS_DEPENDENCY_MARKERS` (`access`, `ambulance`, `repair crew`, `corridor`), or upstream asset sector `sector(u)`.
- **Valid Infrastructure Feedback Cycles:** DIGITWIN does **not** enforce a universal DAG constraint. Bidirectional physical loops (e.g., power substation $\leftrightarrow$ water pumping station cooling loop) are preserved cleanly via synchronous double-buffered fixed-point iteration, while `validate_graph_integrity()` flags only structural defects (`self_loops` and `dangling_edges`).

---

## 2.5 Spatial Hazard Exposure & Geometry Validation (M2.2)

- **CRS & Distance Projection Basis:**
  - All GeoJSON polygons, facility coordinates, and imported GIS layers use **WGS84 (`EPSG:4326`, `[lng, lat]`)** at ingestion and API boundaries.
  - **Flood Polygon Intersection:** Evaluated via PostGIS `ST_Intersects(Point, Polygon/MultiPolygon, SRID 4326)` on PostgreSQL/PostGIS, with an exact pure-Python/JS OGC boundary-inclusive ray-casting + hole-exclusion equivalent (`point_intersects_geojson` in `app/core/spatial_hazard.py`, `pointIntersectsGeoJSONJS` in `js/app.js`). Over sub-20 km municipal polygons, planar degree vs geodesic boundary error is `< 0.01%`.
  - **Cyclone Distance/Radius Exposure:** Evaluated in **true WGS84 geodesic kilometers / meters** (`R = 6,371,000 m`) via `haversine_distance_m` / `ST_Distance(point::geography, center::geography)`:
    - Outer Storm Surge / Exposure Reach (`surge_radius_km`, configurable `0.5–100 km`, UI choices `8 / 12 / 20 km` -> exact `8,000 / 12,000 / 20,000 m`) flags assets inside `d_km <= surge_radius_km` as `exposed`.
    - Severe Core Radius (`core_radius_km = surge_radius_km * severity_core_fraction`, default `cat1=0.65`, `cat3=0.85`, `cat4=1.00`) partitions exposed assets into `exposed_core` vs `exposed_outer_band` (`CycloneExposureConfig`).
- **Geometry Validity & Interior Representative Points:**
  - `validate_geojson_geometry()` rejects malformed/unclosed polygon rings, zero-area rings, and self-intersecting edges (`422`); PostgreSQL/PostGIS runs `ST_IsValid()` and `ST_PointOnSurface()` directly in SQL (`app/database.py`). Pure-Python `representative_point_on_surface()` matches `ST_PointOnSurface` via scanline interior bisection on concave polygons.
- **Strict Separation Between Exposure and Physical Damage:**
  - Polygon/radial intersection establishes **spatial exposure only** (`hazard_exposed`, `exposure_status`, `hazard_distance_m`). Because facility plinth elevation (m), flood depth (m), structural wind ratings (km/h), and empirical fragility curves are unavailable for synthetic demo data, `exposure_only=True` returns purely spatial exposure (`resilience_score=100.0`, zero fabricated structural damage), while default tabletop runs label triggered core intersections explicitly via `damage_basis = "spatial_*_synthetic_tabletop"`.

---

## 3. Double-Buffered Per-Service-Class Cascade Semantics (M2.1 Model)

Let integer clamped simulation hour be $t \in [0, 24]$. Root hazard shocks $S_0$ plus `manual_fault_ids` minus `repaired_ids` are clamped to `status = "disrupted"` and capacity $0.0\%$.

At iteration pass $k \ge 1$, every non-shock node $v$ is evaluated strictly against the frozen previous pass snapshot $\text{prev}$ in canonical node ID order (`sorted(V)`), writing to a separate `next` snapshot:

1. **Remaining Onsite Reserve Autonomy:**
   $$b_v(t) = \max(0, B_v - t)$$

2. **Within-Class Service Availability ($S_{c,\text{raw}}(v)$) Using Edge Weight $w_e \in [0, 1]$:**
   For each distinct utility service class $c \in \{\text{PWR}, \text{WTR}, \text{TEL}, \text{UTILITY}\}$ present in incoming edges $E_c(v)$, using $\text{prev}[u]$ fractional capacity $a_u = \text{cap}_{\text{prev}}(u)/100.0 \in [0, 1]$:
   - **Single-Feed (`|E_c(v)| = 1`) or Series-Required (`class_aggregation[c] = "all_required_and"`):**
     Each edge $e=(u,v)$ delivers proportional service retention $s_e = 1.0 - w_e \cdot (1.0 - a_u)$, composed via limiting bottleneck $S_{c,\text{raw}}(v) = \min_{e \in E_c(v)} s_e$.
     - When $w_e = 1.0$ and $a_u = 0.0$: $S_{c,\text{raw}} = 0.0$ (complete service loss).
     - When $w_e = 0.6$ and $a_u = 0.0$ (auxiliary link): $S_{c,\text{raw}} = 0.40$ (weighted partial degradation).
   - **Same-Class Redundant Paths (`|E_c(v)| > 1`, default `"redundant_or"` — synthetic assumption pending utility engineer validation):**
     Each feed delivers $d_e = w_e \cdot a_u$:
     $$S_{c,\text{raw}}(v) = \begin{cases} 1.0 & \text{if } \forall e \in E_c(v),\; a_u \ge 1.0 \\ 0.0 & \text{if } \max_{e \in E_c(v)} d_e = 0.0 \\ \min\!\left(\text{redundant\_margin\_cap},\; \max_{e \in E_c(v)} d_e\right) & \text{otherwise} \end{cases}$$
     where configurable `redundant_margin_cap = 0.95` marks loss of $N-1$ redundancy margin, and e.g. `pwr-4 -> med-1` ($w=0.7$) yields exact `70.0%` capacity when `pwr-2` fails.

3. **Reserve Buffer & Emergency Bypass Protection per Class:**
   For each class $c \in E_{\text{util}}(v)$ where $S_{c,\text{raw}}(v) < 1.0$:
   - If $b_v(t) > 0$ and $c \in \text{backup\_protected\_classes}$ (default `("PWR", "WTR", "TEL", "UTILITY")`):
     $$S_c(v) = \max(S_{c,\text{raw}}(v),\; \text{backup\_capacity\_floor}), \quad \text{default } \text{backup\_capacity\_floor} = 0.50$$
   - Else if $v \in \text{repaired\_ids}$:
     $$S_c(v) = \max(S_{c,\text{raw}}(v),\; \text{bypass\_capacity\_floor}), \quad \text{default } \text{bypass\_capacity\_floor} = 0.75$$
   - Else $S_c(v) = S_{c,\text{raw}}(v)$.

4. **Cross-Sector Limiting Composition (`AND` Across Essential Services):**
   If $v$ has utility dependencies, utility readiness is the minimum across required service classes (power loss cannot be masked by surviving water):
   $$U(v) = \min_{c \in U_{\text{classes}}(v)} S_c(v)$$
   *(If $v$ is completely blacked out in utility service, $U(v) = 0.0$.)*

5. **Localized Physical Road/Crew Access Factor ($F_{\text{ACCESS}}(v)$):**
   For incoming `ACCESS` edges $E_{\text{acc}}(v)$, raw corridor availability $S_{\text{acc,raw}}$ follows the same weighted rule (`redundant_or` when multiple corridors exist). Unless `propagate_access_degradation=True`, access disruption lowers $v$'s own logistics effectiveness without injecting synthetic electrical degradation downstream:
   $$F_{\text{ACCESS}}(v) = 1.0 - \alpha_{\text{access}} \cdot (1.0 - S_{\text{acc,raw}}(v)), \quad \text{default } \alpha_{\text{access}} = 0.15$$
   When utility readiness $U(v) > 0$, combined effective capacity is $\text{cap}_{\text{next}}(v) = \operatorname{clamp}_{[0, 100]}(100.0 \cdot U(v) \cdot F_{\text{ACCESS}}(v))$.

6. **Fixed-Point Termination:**
   Pass $k$ commits $\text{prev} \leftarrow \text{next}$ and terminates when all node `(status, operational_capacity, access_blocked_by, failure_reason)` tuples match or `iterations == max_iterations`.

### Documented Behavioral Corrections vs Prototype v1
- **Cross-sector `OR` bug resolved:** Previously, losing `wtr-pk-1` while keeping `pwr-pk-2` kept `wtr-pk-2` and `med-pk-2` artificially `"operating on secondary supply"` at `65%`. Under M2.1, `WTR` and `PWR` are evaluated independently and composed via limiting `AND`, while `pwr-4 -> med-1` ($w=0.7$) legitimately yields `70.0%` intra-sector `PWR` redundancy.
- **Phantom road-to-voltage cascade eliminated:** Previously, debris on `trn-3` (North River Arterial Bridge) degraded `pwr-1` (`85%`) and falsely degraded `wtr-1`/`wtr-2`/`wtr-4` as `"upstream voltage degradation"`. Under default M2.1 (`propagate_access_degradation=False`), blocked road access marks `pwr-1` and `trn-4` logistics-degraded and blocks optimizer repairs behind `trn-3` (`access_blocked_by`), without inventing unpowered downstream nodes.

---

## 4. Resilience Score Calculation
Continuous criticality-weighted infrastructure health:
$$R(t) = \operatorname{clamp}_{[0, 100]}\!\left( \frac{\sum_{v \in V_{\text{region}}} w_v \cdot \left(\frac{\text{cap}_v(t)}{100.0}\right)}{\sum_{v \in V_{\text{region}}} w_v} \times 100 \right)$$
For empty diagnostic regions ($V_{\text{region}} = \emptyset$), $R(t) = 0.0\%$. Both Python backend and client `js/app.js` implement identical double-buffered equations.

---

## 5. Recovery Priority, Closed-Loop Uplift & Precedence Constraints (M2.3)
Let $C = \{v \in V_{\text{region}} : \text{status}_v \in \{\text{disrupted}, \text{at\_risk}, \text{degraded}\}\}$. For each candidate $i \in C$ with criticality weight $w_i$, downstream dependent count $D_i = |\text{desc}(i)|$, direct lost capacity $(100 - \text{cap}_i)$, and downstream criticality sum $\sum_{k \in \text{desc}(i)} w_k$:
- **`bottleneck_cascade`:** $S_i = 15 w_i + 20 D_i + 6 \sum_{k \in \text{desc}(i)} w_k$
- **`life_safety`:** $S_i = 15 w_i^2 + \text{bonus}_{\text{sector}} + 10 D_i$ ($\text{bonus} = 40$ for `MED`, $25$ for `WTR`)
- **`rapid_feasibility`:** $S_i = 1000 \cdot \frac{20 w_i + 15 D_i}{\max(1, d_i \cdot c_i)}$
- **`balanced`:** $S_i = 20 w_i + 18 D_i + 4 \sum_{k \in \text{desc}(i)} w_k - 1.5 d_i$

*(Synthetic assumption notice: all repair durations $d_i$, repair costs $c_i$, crew/equipment requirements $r_{i,m}$, and priority coefficients are synthetic planning weights pending utility crew calibration.)*

### Resource, Shift-Horizon & Precedence Constraints
Enforced symmetrically across OR-Tools MIP (`start_hr` continuous schedule + binary `x[i]`) and heuristic fallback:
- Resource caps: $\sum_{i \in C} r_{i,m} x_i \le \text{Avail}_m \quad \forall m \in \{\text{teams}, \text{techs}, \text{vehicles}, \text{heavy}, \text{pumps}, \text{generators}\}$
- Shift horizon & duration bound: $s_i + d_i \cdot x_i \le H_{\text{max\_shift}}$, and $d_i > H_{\text{max\_shift}} \implies x_i = 0$
- Road/crew access precedence (`big_M`): $\forall b \in \text{access\_blocked\_by}(i) \cap C,\; x_i \le x_b$ and $s_i \ge s_b + d_b x_b - M(1 - x_i)$
- Discrete precedence + crew/fleet pool makespan: every selected action $i$ receives explicit `(scheduled_start_hr, scheduled_finish_hr)` honoring both upstream `access_blockers` completion and concurrent resource-pool release, yielding true makespan $\text{makespan} = \max_{i \in S} \text{finish}(i)$ rather than naive parallel $\max_i d_i$.

### Closed-Loop Network Resilience Uplift (No Double-Counting)
Instead of summing only repaired node weights ($w_i \cdot (100 - \text{cap}_i)/100$), M2.3 re-runs an isolated `CascadeSimulationEngine` copy over the exact pre-repair `simulation_context` (`initial_disrupted_ids`, `time_hour`, `manual_fault_ids`, `hazard_exposure`) with $R_{\text{selected}} = \{\text{repaired\_ids}\}$ added:
$$\Delta R_{\text{net}} = R(V_{\text{after}}) - R(V_{\text{baseline}})$$
Disjoint partition into direct vs indirect service restoration ($\sum_{i \in R_{\text{selected}}} \neq \text{indirect}$):
$$\Delta R_{\text{direct}} = \frac{\sum_{i \in R_{\text{selected}}} w_i \cdot \frac{\text{cap}^{\text{after}}_i - \text{cap}^{\text{base}}_i}{100}}{\sum_{v \in V_{\text{region}}} w_v} \times 100, \qquad \Delta R_{\text{indirect}} = \frac{\sum_{j \notin R_{\text{selected}}} w_j \cdot \frac{\text{cap}^{\text{after}}_j - \text{cap}^{\text{base}}_j}{100}}{\sum_{v \in V_{\text{region}}} w_v} \times 100$$
By construction, $\Delta R_{\text{net}} = \Delta R_{\text{direct}} + \Delta R_{\text{indirect}}$ (within single rounding precision) with **zero double-counting**.

### Solver Optimality Honesty & Infeasibility Classification
- **`is_mathematically_optimal`:** `True` only when OR-Tools `SCIP`/`CBC` proves `pywraplp.Solver.OPTIMAL`; `False` for `FEASIBLE`, greedy heuristic fallback (`HEURISTIC_ALLOCATED`, explicitly labelled `"Suboptimal / Non-Optimal Fallback"`), or `INFEASIBLE_UNDER_CONSTRAINTS`.
- **`INFEASIBLE_UNDER_CONSTRAINTS` / `NOMINAL_NO_REPAIRS_NEEDED`:** Explicit optimization status + human-readable `infeasibility_reasons` when candidates exist but zero repairs fit under active crew, equipment, blocker, or shift constraints.

---

## 6. Bounded Sensitivity & Parameter Uncertainty Methodology (M2.4)

### Parameter Uncertainty Register & Provenance Separation
All parameters entering spatial exposure, cascade propagation, and recovery optimization are explicitly classified in `app/core/sensitivity.py` (`PARAMETER_UNCERTAINTY_REGISTER`) across 4 provenance tiers:
1. **`observed_or_external`:** `repair_resources` (available teams, technicians, vehicles, heavy gear, pumps, generators — external DEOC dispatch roster).
2. **`synthetic_assumption`:** `asset_criticality` (`[1, 5]`), `edge_weight` (`[0.1, 1.0]`), `backup_duration` (`[0, 72]` h), `backup_capacity_floor` (`[0.05, 0.95]`), `repair_duration` (`[1, 72]` h), `repair_cost` (`[1, 10000]` $k), `cyclone_surge_radius` (`[0.5, 100.0]` km), and `flood_zone_scale` (`[0.5, 2.0]` linear polygon scaling about `ST_PointOnSurface`).
3. **`engineering_calibrated`:** Currently **none** (marked explicitly uncalibrated until line-department review).
4. **`unknown` (non-sweepable):** `flood_depth_fragility_curves`, `wind_gust_fragility_thresholds`, and `inter_asset_travel_time_matrix` — excluded from sensitivity sweeps and blocked with HTTP `422` if requested, preventing false confidence from missing physical models.

### End-to-End Bounded Propagation & Formal Metrics
For every parameter vector $\theta_k$ in One-At-a-Time (OAT) bounds $[\theta^{\text{lower}}_p, \theta^{\text{upper}}_p]$ (default $[-20\%, +20\%]$, constrained within domain bounds and `MAX_ALLOWED_SCENARIOS = 80`) and optional seeded uniform multi-parameter exploration (`random.Random(seed)`):
1. Apply valid clamped perturbations $\theta_k$ directly to network assets, edges, `CascadeModelConfig`, and spatial hazard geometries.
2. Execute `resolve_spatial_hazard_exposure` $\rightarrow$ `CascadeSimulationEngine.run_simulation` $\rightarrow$ `RecoveryOptimizer.solve_recovery_plan` end-to-end (never post-hoc percentage curve fitting).
3. Compute across all $N$ evaluated scenarios:
   - **Envelope & Swings:** $R_{\min}, R_{\text{base}}, R_{\max}$, span $\Delta R_{\text{span}} = R_{\max} - R_{\min}$, makespan bounds $[T_{\min}, T_{\max}]$, infeasible count $N_{\text{infeasible}}$.
   - **Parameter Impact Rank:** Sort descending by $\max(|R(\theta^{\text{lower}}_p) - R_{\text{base}}|, |R(\theta^{\text{upper}}_p) - R_{\text{base}}|)$ with relative sensitivity $\frac{\Delta R}{R_{\text{base}}} \times 100\%$.
   - **Recommendation Robustness (Explicit Mathematical Definition):** For each candidate asset $i$, selection stability index is defined strictly over evaluated bounds as:
     $$\text{Stability}(i) = \frac{1}{N} \sum_{k=1}^{N} \mathbf{1}\!\big[(i \in S_k) \equiv (i \in S_{\text{base}})\big], \qquad \text{RankVolatility}(i) = \max_k r_k(i) - \min_k r_k(i)$$
     *(Statistical boundary: Stability indices and uniform sample sweeps quantify deterministic sensitivity under synthetic model assumptions — **never** calibrated probability distributions or real-world failure likelihoods.)*

### Measured Benchmark Envelope & Latency (Windows Python 3.11 / Heuristic Mode, 22 Bhimavaram Assets)
- **`bhm_flood` (`T+4h`, `±20%` OAT, `19` runs):** `94.33 ms`, resilience `[56.8%, 57.9%, 66.8%]` (`span = 10.0 pts`), `#1 = edge_weight` (`8.9 pts`), `#2 = backup_duration` (`2.9 pts`).
- **`bhm_cyclone` (`cat4 12km`, `T+6h`, `±20%` OAT, `19` runs):** `115.18 ms`, resilience `[38.8%, 47.4%, 55.3%]` (`span = 16.5 pts`), `#1 = cyclone_surge_radius` (`8.6 pts`).
- **`bhm_cyclone` (`cat4 20km`, `T+4h`, `±20%` + `16` seeded runs, `35` runs):** `312.16 ms`, resilience `[0.0%, 10.6%, 35.3%]`, makespan `[4h, 14h, 17h]`.
- **`bhm_flood` (`3`-step grid + `50` seeded runs, `69` runs):** `516.98 ms` (`~7.5 ms/scenario`).
