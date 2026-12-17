# DIGITWIN – Participating Agency Data Request Specification (Pilot Phase 2)

> **Purpose:** Formalize the sanitized geospatial, infrastructure topology, historical disaster, and field-resource datasets requested from APSDMA and participating line departments prior to calibrating a controlled West Godavari pilot.  
> **Data Handling Notice:** Request **sanitized/approved** non-classified extracts first. Do **not** upload restricted operational telemetry or credentials during Stage A/B testing without formal departmental clearance and `DIGITWIN_AUTH_MODE=strict` behind approved TLS infrastructure.

---

## 1. Geospatial & Infrastructure Asset Inventory (`CSV` or `GeoJSON`, WGS84 `EPSG:4326`)

Each submitted dataset must include asset ID (`feature_id`), official/anonymized facility name, sector code (`PWR`, `WTR`, `MED`, `TEL`, `TRN`, `ADMIN`, `HAZARD`), decimal degree coordinates (`latitude`, `longitude` in `EPSG:4326`), criticality rating (`1–5`), backup autonomy (`backup_cap_hours`), and dataset version/date.

| Request ID | Participating Agency | Required Layer / Dataset | Critical Fields Needed for Simulation | Acceptable Format |
| :--- | :--- | :--- | :--- | :--- |
| **REQ-GIS-01** | **APSAC / Revenue Dept / APSDMA** | Administrative boundaries (`district`, `mandal`, `village`) & Flood/Cyclone shelter points (`shelter_evacuation`) | Census/LGD code, polygon boundary (`MultiPolygon`), shelter capacity, flood elevation threshold | GeoJSON / GeoPackage (`EPSG:4326`) |
| **REQ-GIS-02** | **APTRANSCO / APEPDCL / APSPDCL / APCPDCL** | Grid substations (220kV/132kV/33kV), distribution transformers/hubs, primary feeder lines (`power_infrastructure`) | Asset ID, rated kVA/MW capacity, switchyard flood plinth height, onsite DG backup hours, dual-feed status | GeoJSON / CSV (`EPSG:4326`) |
| **REQ-GIS-03** | **CDMA (Municipal Admin) / RWS&S** | Water Treatment Plants (WTPs), intake sluices, booster pumping stations, OHSR storage tanks (`water_infrastructure`) | Plant capacity (MLD), gravity reserve hours, pump power voltage dependency, DG backup fuel hours | GeoJSON / CSV (`EPSG:4326`) |
| **REQ-GIS-04** | **Health, Medical & Family Welfare Dept** | District/Area Hospitals, CHCs, PHCs, cold-chain depots (`medical_facility`) | Total beds, ICU/ventilator/dialysis count, diesel generator capacity & autonomy hours (`backup_cap_hours`), ambulance bay access | GeoJSON / CSV (`EPSG:4326`) |
| **REQ-GIS-05** | **DoT / BSNL / Licensed TSPs** | Central optical fiber exchanges, priority cell towers, emergency VHF/dispatch hubs (`telecom_infrastructure`) | Tower/exchange tier, battery bank + DG backup autonomy hours, fiber backhaul parent node | GeoJSON / CSV (`EPSG:4326`) |
| **REQ-GIS-06** | **Roads & Buildings (R&B) / NHAI / APSRTC** | Arterial bridges, causeways, flood-prone road corridors, transit/relief depots (`road_bridge`) | Span/corridor ID, deck elevation / submergence depth trigger (m), alternate bypass route availability | GeoJSON / LineString (`EPSG:4326`) |
| **REQ-GIS-07** | **CWC / Water Resources Dept / IMD / INCOIS** | Historical & design flood inundation polygons and coastal storm-surge/wind-swath zones (`flood_inundation_zone`, `cyclone_exposure_zone`) | Return period (`25yr`/`50yr`/`100yr`), depth band (m), cyclone surge buffer (km), wind speed band (km/h), event date | GeoJSON / Shapefile (`EPSG:4326`) / GeoTIFF |

---

## 2. Inter-Sector Dependency Topology Matrix (`dependency_edges`)

Because cascading failures depend on physical connectivity rather than proximity alone, agencies are requested to provide directed service links (`from_asset_id -> to_asset_id`):

| Dependency Class | Requested From | Required Fields | Example Physical Link |
| :--- | :--- | :--- | :--- |
| **Electrical Feeder Links** | DISCOMs + Water + Health + Telecom | `from_substation_id`, `to_facility_id`, `feed_role` (`primary` / `secondary_redundant`) | Substation Alpha → Central WTP (Primary), Substation Beta → Hospital (Redundant) |
| **Potable Water Supply Links** | Municipal Engineering / RWS&S + Health | `from_wtp_or_tank_id`, `to_facility_id`, `criticality_weight` (`0.1–1.0`) | WTP → Hospital Emergency Storage |
| **Telecom Control / SCADA Links** | BSNL / TSPs / DISCOM | `from_exchange_id`, `to_dispatch_or_substation_id`, `link_type` | Optical Exchange → Emergency Dispatch Trunk |
| **Physical Road / Bridge Access Links** | R&B + DEOC Logistics | `from_bridge_or_corridor_id`, `to_facility_cluster_id`, `detour_available` (`Y/N`) | North Arterial Bridge → Northern Substation & Trauma Center (Access blocker) |

---

## 3. Historical Incident & Calibration Dataset (Phase 4 Validation)

To replace synthetic assumptions with empirically checked parameters, APSDMA and DEOCs are requested to supply anonymized records from **1–2 documented past flood or coastal cyclone events** in the pilot corridor:
1. **Event Hazard Footprint:** Observed wind speeds (km/h), rainfall totals (mm), river gauge flood peak, or storm surge inundation extent.
2. **Observed Facility Outage Timeline:** Recorded outage start time, cause (`direct damage` vs `upstream power loss` vs `fuel exhaustion`), duration on diesel/battery reserve, and actual restoration time per facility.
3. **Access Blockages:** Documented bridges/roads closed by waterlogging or fallen trees/poles and hours required to clear corridor access.

---

## 4. Field Resource & Repair Logistics Baseline (`resources`)

To calibrate `RecoveryOptimizer` constraints against real district capabilities, DEOC / Line Departments are requested to confirm nominal district fleet availability and typical repair effort per damage tier:
1. **Available District Quotas:**
   - Emergency Repair Teams (crew count)
   - Electrical & Water/Drainage Technicians
   - Utility Trucks & Emergency Response Vehicles
   - Heavy Excavators / Cranes
   - Mobile Dewatering Pumps
   - Mobile Generators (e.g., `250–500 kVA`)
   - Standard Shift Window (`max_shift_hours`, e.g., `12h` or `24h`)
2. **Typical Mean Time to Repair (`repair_time_hrs`):** Estimated restoration hours for flooded switchyards, snapped 33kV/11kV feeders, WTP dewatering, bridge debris clearance, and fiber splicing.

---

## 5. Minimum Acceptance Rules Before Data Ingestion
All submitted GIS files will be verified using `POST /api/v1/gis/validate` and rejected unless:
- Coordinates conform to `EPSG:4326` (`lon`, `lat`) with zero `null`/`NaN` geometries.
- Every record contains unique `feature_id`, valid `sector`, and integer `criticality` (`1–5`).
- Department source name and dataset version/date are recorded for provenance tracking.
