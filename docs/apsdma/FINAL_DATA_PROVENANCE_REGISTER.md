# DIGITWIN – Final Data Provenance & Calibration Register

**Updated:** `2026-12-23`  
**Core Integrity Rule:** Every asset row, geospatial layer, hazard rule, and parameter in DIGITWIN is strictly classified by provenance. Zero authentic Government of Andhra Pradesh infrastructure coordinates or outage histories are embedded in source control.

---

## 1. Repository Asset & Geometry Provenance

| Dataset / Module | Classification | Provenance / Source | Usage & Boundary |
| :--- | :---: | :--- | :--- |
| **`app/seed_data.py` (`Bhimavaram: 22`, `Palakollu: 10`, `30 + 12` edges)** | **`synthetic_assumption`** | Synthetic demonstration network authored for West Godavari coastal/delta scenarios (`[DEMO]` tag on all names). | Demonstration & deterministic automated verification only; never valid for operational utility dispatch. |
| **Default Hazard Polygons & Tracks (`app/core/spatial_hazard.py`)** | **`synthetic_assumption`** | Canonical `EPSG:4326` bounding polygons & cyclone eye coordinates (`16.515, 81.535` etc.) synced between PostGIS, Python & Leaflet. | Replaced cleanly at runtime whenever custom GeoJSON or onboarded `gis_datasets` are supplied via `M2.2`/`M2.5`. |
| **GIS Ingestion Schemas (`app/core/gis_ingestion.py`, `app/core/gis_workspace.py`, `scripts/prepare_ap_gis.py`)** | **`production_interface_ready`** | Strict `EPSG:4326` validator, `ST_PointOnSurface`, `ST_DWithin::geography`, and physical depth/wind fragility evaluator (`evaluate_physical_fragility_if_supplied`). | Requires authorized APSDMA / APTRANSCO / RWS&S / Health / DoT / R&B layers before pilot use (`AGENCY_DATA_REQUEST.md`). |
| **Historical Validation Template (`docs/apsdma/templates/historical_event_schema.json`)** | **`synthetic_benchmark_template`** | Structural JSON schema consumed by `scripts/validate_historical.py` and `app/core/historical_replay.py`. | Pre-populated only with synthetic schema format; awaits sanitized APSDMA SEOC / DEOC historical outage logs (`T6.1`). |

---

## 2. Authoritative Andhra Pradesh & Indian Agency Reference Register (`M2.5`)

*(Full survey table in [`docs/apsdma/M25_DATA_ACQUISITION_AND_CALIBRATION_REPORT.md`](./M25_DATA_ACQUISITION_AND_CALIBRATION_REPORT.md).)*

1. **APSDMA / APSDMA GIS Portal** (`https://apsdma.ap.gov.in/`, `https://apsdmagis.ap.gov.in/gisportal/`) — Official flood risk indices, rainfall, reservoir bulletins, and GeoJSON/KML/CSV hazard overlays (**Official Portal; Feeder/Asset topology restricted**).
2. **NRSC / ISRO Bhuvan** (`https://bhuvan.nrsc.gov.in/`, `https://www.nrsc.gov.in/`) — AP Flood Hazard Zonation & satellite inundation polygons (`EPSG:4326`).
3. **India Meteorological Department (IMD)** (`https://mausam.imd.gov.in/`) — Official Bay of Bengal cyclone tracks, wind speed (`km/h`/`knots`), and pressure/warning classifications.
4. **INCOIS Storm Surge Early Warning System** (`https://incois.gov.in/`) — Coastal peak storm surge advisories (`m`).
5. **Central Water Commission (CWC KGBO)** (`https://cwc.gov.in/`) — Godavari gauge telemetry (`Chinturu`, `Kunavaram`, `Rajahmundry`, `Dowlaiswaram`, `Atreyapuram`, `Indirasagar/Polavaram`).
6. **Central Electricity Authority (CEA)** (`https://cea.nic.in/`) — Statutory Grid Standards & Communication Standards (`N-1` contingency, ERS, `< 16h/month` comms availability target) informing `M2.1` intra-class `PWR` redundancy & `M2.3` precedence logic (`engineering_calibrated` qualitative design prior).
7. **OGD Platform India & APSAC / APRIS / APIIC** (`https://www.data.gov.in/`, `https://ap.data.gov.in/`, `https://apsac.ap.gov.in/`, `https://stategisportal.nic.in/`, `https://apindustrialmap.com/`) — Facility directories & road/substation admin layers subject to inter-departmental onboarding.
8. **OpenStreetMap / OpenInfraMap / HDX India** (`https://www.openinframap.org/`, `https://data.humdata.org/`) — Community ODbL secondary screening context only; **never official engineering truth**.
