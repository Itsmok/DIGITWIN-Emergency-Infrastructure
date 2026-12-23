# DIGITWIN – Phase 2 M2.5: Official Data Acquisition & Scientific Calibration Report

**Branch:** `feat/apsdma-phase2-scientific-validation`  
**Audit Date:** `2026-12-23`  
**Data Integrity Classification:** **Zero official government infrastructure coordinates or outage histories were invented or scraped into the repository.** All Bhimavaram (`22`) and Palakollu (`10`) baseline assets remain explicitly tagged as `Synthetic [DEMO]`. Where public authoritative agency portals exist without downloadable substation/feeder/plinth records, **end-to-end ingestion, ETL, unit-normalization, GIS workspace activation, and fragility evaluation pipelines** were implemented and verified on reproducible synthetic payloads.

---

## 1. Authoritative Andhra Pradesh & Indian Agency Source Inventory

Every portal below was researched during Phase C. Provenance categories distinguish **Official Authority Portals**, **Published Regulatory / Engineering Standards**, and **Crowdsourced Secondary Baselines**:

| Agency / Portal | Official URL(s) | Geographic Coverage & Scope | Native Formats & CRS | Engineering Units & Definitions | Licensing / Access Boundary | Calibration Suitability & Missing Fields |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **APSDMA (Andhra Pradesh State Disaster Management Authority)** | `https://apsdma.ap.gov.in/`, `https://apsdmagis.ap.gov.in/gisportal/` | Statewide (26 districts), SEOC `1070`, Rainfall Monitoring, Reservoir Status, LAMS, Check My Flood Risk, GIS Portal & Open Data Lab | CSV, KML, GeoJSON, GeoTIFF, WMS, WFS (`EPSG:4326` / Web Mercator) | Rainfall (`mm`), reservoir inflow/outflow (`cusecs` / `TMC`), village flood risk index | State government public portal; restricted layers require departmental clearance | **High for hazard overlays** (`flood_inundation_zone`, rainfall). Missing public substation feeders, hospital DG fuel logs, and historical asset restoration timestamps |
| **NRSC / ISRO Bhuvan & Flood Hazard Zonation Atlas** | `https://bhuvan.nrsc.gov.in/`, `https://www.nrsc.gov.in/` | Andhra Pradesh Flood Hazard Atlas & near-real-time RISAT-1A/Sentinel-1 flood inundation polygons | WMS/WFS, GeoTIFF, Shapefile (`EPSG:4326`) | Multi-decadal flood frequency categories; satellite standing-water boundary polygons | ISRO/NRSC Bhuvan terms (non-commercial public disaster advisory) | **High for M2.2/M2.5 flood polygons** (`flood_inundation_zone`). Lacks asset-level water depth (`depth_m`) unless fused with high-res DEM |
| **IMD (India Meteorological Department)** | `https://mausam.imd.gov.in/` | Bay of Bengal cyclone tracks (observed + forecast), wind warnings, Quantitative Precipitation Forecasts (QPF) | Bulletins, synoptic track charts, gridded rain | Wind knots / `km/h` sustained 3-min/3-sec gust, pressure (`hPa`), IMD cyclone classes (`CS`/`SCS`/`VSCS`/`ESCS`/`SuCS`) | Official GoI meteorological agency public warnings | **High for cyclone core/outer swath radii** (`cyclone_surge_radius`) & wind speed (`wind_gust_kmph`). District asset wind fragility requires structural ratings |
| **INCOIS (Storm Surge Early Warning System - SSEWS)** | `https://incois.gov.in/` | Andhra Pradesh coastal districts (Srikakulam through Tirupati / coastal delta) | Operational storm surge advisories & coastal inundation maps | Peak storm surge height above astronomical tide (`m`), inland penetration reach | GoI MoES operational early warning portal | **High for coastal surge reach**. Sub-kilometer inundation polygons require APSDMA/INCOIS shape exchange |
| **Central Water Commission (CWC) — KGBO Hyderabad** | `https://cwc.gov.in/` | Godavari Basin in AP: level stations (**Chinturu**, **Kunavaram**, **Rajahmundry**, **Dowlaiswaram**, **Atreyapuram**) + inflow (**Indirasagar / Polavaram Dam**) | Telemetry bulletins & basin forecasts (`24–48h` lead) | River stage (`m` vs Warning / Danger Level), dam inflow/release | Official MoJS river forecasting authority | **Medium-High for riverine flood trigger context**. River stage must be mapped to levee breach / contour polygons via APSDMA/WRD |
| **Central Electricity Authority (CEA) Grid & Communication Standards** | `https://cea.nic.in/` | National transmission & substation standards applicable to APTRANSCO (`400/220/132 kV`) & DISCOMs | Statutory regulations PDF (`Grid Standards`, `Manual on Transmission Planning Criteria`, `Communication Standards`) | Mandatory **N-1 contingency** criterion, Emergency Restoration Systems (**ERS**), substation comms outage ceiling **`< 16 hrs/month`** & **`< 48 hrs/12-month`** | Statutory Government of India regulations | **High as engineering design prior**: justifies DIGITWIN M2.1 N-1 intra-class `PWR` redundancy & M2.3 ERS repair precedence; does **not** supply local feeder topology |
| **OGD Platform India & AP Open Data Portal** | `https://www.data.gov.in/`, `https://ap.data.gov.in/` | Statewide health directories, NHM statistics, demographic & civic infrastructure tables | CSV, JSON, XLS, XML API | Facility directory counts, district/mandal administrative codes (LGD) | National Data Sharing & Accessibility Policy (NDSAP) — Open Govt License India | **Medium for facility names/counts**. Often lacks sub-meter lat/lng, DG capacity, or bed criticality tiers |
| **APSAC / AP State GIS Portal / APRIS / APIIC Open GIS** | `https://apsac.ap.gov.in/`, `https://stategisportal.nic.in/`, `https://apindustrialmap.com/` | State admin boundaries, AP Road Information System (APRIS), APIIC Grid Substations & Power Grid visual layers | ArcGIS REST feature services, Web GIS portals (`EPSG:4326` / UTM) | Road surface, habitation connectivity, transformer/substation locations | State agency portals; bulk engineering download subject to state GIS clearance | **High for pilot spatial onboarding** once formal APSDMA -> APSAC layer transfer is sanctioned |
| **OpenStreetMap / OpenInfraMap / HDX India Health** | `https://www.openinframap.org/`, `https://data.humdata.org/` | Crowdsourced substations, power lines, roads, hospitals in AP | GeoJSON, `.osm.pbf`, `.shp`, CSV (`EPSG:4326`) | Geometry + community OSM tags (`power=substation`, `amenity=hospital`) | **ODbL** (crowdsourced community data — *not official survey truth*) | **Published Secondary Screening Only**. Suitable for layout visualization or boundary QA, never as sole operational feeder truth |

---

## 2. Engineering Assessment: What Is Calibrated vs. What Remains Blocked on External Data

| Model Component | Provenance Classification | Current Reality in DIGITWIN |
| :--- | :---: | :--- |
| **Topological N-1 Same-Class Redundancy vs Cross-Sector AND** | **`engineering_calibrated` (qualitative standard)** | Grounded in CEA Grid Standards N-1 criterion and physical emergency power/water/telecom separation (`PWR`/`WTR`/`TEL`/`ACCESS`). Quantitative load-share edge `weight` (`0.6–1.0`) remains a **synthetic assumption** pending APTRANSCO/DISCOM feeder share tables. |
| **Spatial Containment (`ST_Intersects`), Geodesic Radii (`ST_Distance::geography`), `ST_PointOnSurface`** | **`verified_computational_geometry`** | Verified against live `PostGIS 3.4.3` in Run `51281539311`. Spatial coordinates for Bhimavaram (`22`) and Palakollu (`10`) remain **`Synthetic [DEMO]`**. |
| **Physical Fragility Thresholds (`depth_m - plinth_elevation_m >= flood_failure_depth_m`, `wind_gust_kmph >= wind_design_kmph`)** | **`calibrated_interface_ready` / Data `unknown`** | **Pipeline Implemented (`app/core/gis_workspace.py`):** `evaluate_physical_fragility_if_supplied()` triggers calibrated physical failure *only* when both hazard intensity and asset threshold exist; otherwise leaves assets cleanly in `uncalibrated_exposed_ids`. Official DEM/plinth surveys remain **not supplied**. |
| **Asset Backup Autonomy (`backup_cap_hours`), Repair MTTR (`repair_time_hrs`), Costs, & Fleet Counts** | **`synthetic_assumption`** | Current integer tables in `app/seed_data.py` are synthetic demo estimates. Unit-normalization helpers (`backup_minutes -> hours`, `repair_time_minutes -> hours`) are ready in `scripts/prepare_ap_gis.py` & `app/core/gis_workspace.py`. |

---

## 3. M2.5 Technical Capabilities Implemented in Code

1. **GIS-to-Twin Workspace Activation Engine (`app/core/gis_workspace.py`, `app/database.py`, `POST /api/v1/gis/datasets/{dataset_id}/simulate`):**
   - Converts authorized `gis_datasets` + `imported_features` into runnable digital twin simulations (`assets`, `edges`, optional Polygon/MultiPolygon `hazard_geojson`) enforced strictly by `district_scope` RBAC and audit logging (`GIS_WORKSPACE_SIMULATE`).
   - Supports explicit department `depends_on` feeder records (`dependency_basis="explicit_department_record"`) cleanly separated from opt-in spatial proximity edges (`auto_infer_proximity_edges=True` via PostGIS `ST_DWithin::geography` or Python Haversine, tagged `spatial_proximity_heuristic_*`).
   - Evaluates physical flood-depth-above-plinth and wind-gust failure curves whenever supplied (`evaluate_physical_fragility_if_supplied`), never inventing missing thresholds.
2. **Authorized Agency ETL Utility (`scripts/prepare_ap_gis.py`):**
   - Validates CSV and GeoJSON layers into `EPSG:4326` payloads matching `/api/v1/gis/import/geojson`, normalizing minute/hour units cleanly and documenting exact `ogr2ogr -t_srs EPSG:4326` conversion for `.shp`/`.gpkg` files without requiring heavy GDAL binaries in the core container.
3. **End-to-End Report Provenance (`app/routers/export.py`):**
   - `GET /api/v1/export/report/csv` supports optional `dataset_id` metadata and explicitly stamps whether data comes from **`Synthetic [DEMO] Corridor`** or a specific **`Onboarded GIS Provenance`** dataset (`id`, `name`, `version`, `source_department`, `crs`).

---

## 4. Explicit External Dependencies Still Required Before Pilot Go-Live

1. Formal data-sharing request via APSDMA SEOC to **APSAC**, **APTRANSCO / APEPDCL / APSPDCL**, **RWS&S / CDMA**, **Health & Family Welfare**, **DoT / BSNL**, and **AP R&B** (tracked in `AGENCY_DATA_REQUEST.md`).
2. Sanitized historical outage & restoration timelines (`1–2` cyclone/flood events) for **M2.5/T6.1** retrospective calibration via `scripts/validate_historical.py`.
3. District Emergency Operations Centre (DEOC) verified standby fleet & repair MTTR tables.
