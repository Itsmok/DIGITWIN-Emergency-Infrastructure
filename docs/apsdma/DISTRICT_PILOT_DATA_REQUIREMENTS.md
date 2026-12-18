# DIGITWIN – District Pilot Data Requirements & Readiness Specification

**Branch:** `feat/apsdma-phase2-scientific-validation`  
**Context:** Complements [`AGENCY_DATA_REQUEST.md`](AGENCY_DATA_REQUEST.md) and [`DATA_REQUIREMENTS.md`](DATA_REQUIREMENTS.md) with explicit scientific parameters, schema precision, spatial validation rules, and synthetic-vs-real dataset governance required to transition DIGITWIN from `[DEMO]` scenarios to a calibrated West Godavari / Konaseema district pilot.  
**Important Rule:** No real Government of Andhra Pradesh coordinates, substation capacities, or outage histories are fabricated in the repository. All pilot calibration remains **blocked on external departmental datasets** (`Requires external district data`).

---

## 1. Authoritative vs Synthetic Dataset Governance Boundary

| Dataset Tier | Origin & Tagging | Database Table(s) | Simulation Role Today vs Target Pilot |
| :--- | :--- | :--- | :--- |
| **Tier A — Synthetic `[DEMO]` Corridor** | Authored demonstration baselines (`[DEMO]` prefix, `is_simulated=TRUE`) | `assets` (`32` rows), `dependency_edges` (`42` rows) | Preserved permanently for offline/training demos without altering government claims. |
| **Tier B — Sanitized Pilot Onboarding Layers** | APSAC, DISCOMs, Municipal/RWS&S, Health, DoT/BSNL, R&B, CWC/IMD | `gis_datasets` + `imported_features` (`geom` SRID `4326`, provenance JSONB) | Currently stored & RBAC-isolated (`district_scope`); Phase 2–3 couples imported layers directly into runnable simulation workspaces. |
| **Tier C — Historical Calibration Extracts** | Past cyclone/flood DEOC outage & restoration timelines | Future `historical_events` validation JSON/table (offline replay harness) | **Not Supplied.** Required before any predictive accuracy metric can be published. |

---

## 2. Missing Engineering Attributes Required for Scientific Accuracy

The Phase 2 audit identified physical model gaps that existing CSV/GeoJSON templates omit. Participating line departments should supply the following extended fields (nullable initially with conservative defaults documented):

### 2.1 Asset Structural & Hydrological Vulnerability Attributes
| Field Name | Sector(s) | Units / Allowed Values | Why Required (Replaces Current Assumption) | Proposed Department Source |
| :--- | :--- | :--- | :--- | :--- |
| `plinth_elevation_m` | `PWR`, `WTR`, `MED`, `TEL` | Meters above ground level (AGL) or MSL | Enables depth-above-plinth inundation test against CWC/APSDMA flood polygons instead of hardcoded asset IDs. | APTRANSCO/EPDCL, CDMA, Health, R&B |
| `flood_failure_depth_m` | All physical nodes | Meters (`0.2`–`3.0 m`) | Defines submergence trigger threshold (e.g., trench switchgear depth vs elevated transformer). | Utility Engineers |
| `wind_design_kmph` | `PWR`, `TEL`, `TRN` | `km/h` sustained 3-sec gust rating | Enables cyclone wind-swath fragility checks (`cat1` vs `cat3` vs `cat4`). | APTRANSCO, DoT/BSNL, IMD |
| `backup_fuel_type` & `backup_cap_hours` | `PWR`, `WTR`, `MED`, `TEL` | Enum (`diesel`, `battery`, `hybrid`), integer hours | Separates finite battery autonomy (`2–4h`) from refuelable DG sets (`6–48h`) and tracks variable load derating. | Health, DISCOM, Telecom |
| `backup_refuel_interval_hrs` | `MED`, `WTR`, `TEL` | Positive integer or `null` | Models whether road/bridge blockage prevents tanker diesel resupply after initial tank depletion. | DEOC / Health / Municipal Eng |
| `nominal_capacity_value` & `unit` | All | Numeric + unit (`MW`, `MLD`, `Beds`, `Gbps`) | Replaces display string `"66/11kV • 32 MVA"` so partial load-sharing can be computed quantitatively. | Line Departments |

### 2.2 Directed Edge Service & Load-Share Attributes
Current `dependency_edges` contain `(from_asset_id, to_asset_id, dependency_type, weight)`, where `weight` (`0.6–1.0`) is unused at runtime. District data onboarding requires:
- **`service_class` (`PWR` | `WTR` | `TEL` | `ACCESS`):** Required so optimizer/cascade engine **never** treats surviving water supply as electrical redundancy (`OR` only within identical `service_class`, `AND` across distinct essential `service_class` prerequisites).
- **`redundancy_role` (`primary` | `secondary` | `auxiliary_partial`):** Explicit feed classification.
- **`capacity_share_pct` (`0.0–1.0`):** Continuous weight denoting maximum fraction of downstream demand maintainable on that single feeder (e.g., `1.0` for full N-1 redundancy vs `0.65` for constrained bypass).
- **`propagation_delay_hrs` (`0–12`):** Allows gravity water storage or buffer tanks to lag upstream pumping outages instead of failing instantaneously at `T+0h`.

### 2.3 Spatial Hazard Polygon & Raster Attributes (Replacing Static Scenario IDs)
| Hazard Layer | Required Format | Mandatory Scientific Properties |
| :--- | :--- | :--- |
| **`flood_inundation_zone`** | GeoJSON `Polygon`/`MultiPolygon` (`EPSG:4326`) | `depth_m` (or `depth_min_m`/`depth_max_m`), `return_period`, `velocity_mps` (optional), `event_id` |
| **`cyclone_exposure_zone`** | GeoJSON `Polygon`/`MultiPolygon` (`EPSG:4326`) | `wind_gust_kmph`, `surge_height_m`, `cyclone_category`, `advisory_source` (`IMD`/`INCOIS`/`SYNTHETIC`), `timestamp_utc` |
| **`road_corridor_network`** | GeoJSON `LineString`/`MultiLineString` (`EPSG:4326`) | `corridor_id`, `submergence_depth_m`, `bridge_span_m`, `detour_available` (`bool`), `transit_delay_hrs` |

### 2.4 Historical Event & Repair Logistics Calibration Dataset
To satisfy Phase 6 validation and calibrate `RecoveryOptimizer`:
1. **1–2 Sanitized Past Event Logs** (e.g., West Godavari flood or coastal cyclone extract): anonymized hourly status checkpoints (`T+0h, +3h, +6h, +12h, +24h`), distinguishing *direct hazard fault*, *upstream feeder outage*, *battery/DG depletion*, and *restored timestamp*.
2. **District DEOC Fleet & Crew Baselines:** Verified counts of mobile `250–500 kVA` DGs, high-capacity dewatering pumps, crane/earthmover units, utility bucket trucks, lineman teams, and **documented empirical MTTR ranges (`min`, `median`, `max` hours)** per damage severity tier.

---

## 3. Geospatial & Ingestion Quality Gates (To Enforce Before Pilot Go-Live)

1. **CRS & Bounds Gate (`Verified working`):** Strict `EPSG:4326` enforcement + Andhra Pradesh extent `[12.50..19.30°N, 76.60..84.90°E]` checks.
2. **Geometry Integrity Gate (`Phase 2/3 Target`):** Validate closed polygon rings, `ST_IsValid(geom)`, zero self-intersections, and representative `ST_PointOnSurface` centroids for non-Point features (replacing naive vertex averaging).
3. **Topology Referential Gate (`Phase 2 Target`):** Verify imported edge endpoints exist in imported feature IDs (`0` dangling edges), enforce explicit `service_class` tagging, and block silent cross-district leakage (`district_scope`).
4. **Provenance & Classification Tagging (`Partially implemented -> Target`):** Every exported CSV/HTML/JSON report must propagate dataset provenance (`source_department`, `dataset_version`, `is_simulated`) alongside synthetic vs authorized-pilot source flags.
