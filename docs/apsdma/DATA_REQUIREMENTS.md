# DIGITWIN – Andhra Pradesh GIS & Institutional Data Requirements

> **Important Distinction:** Existing Bhimavaram (22 assets) and Palakollu (10 assets) datasets in `app/seed_data.py` are **synthetic demonstration datasets** tagged with `[DEMO]`. They must not be mistaken for official Government of Andhra Pradesh infrastructure inventories.

---

## 1. Authorized Departmental Datasets Needed for Pilot

| Layer Type (`layer_type`) | Proposed Government Provider | Required Attributes | Geometry Type |
| :--- | :--- | :--- | :--- |
| `district_boundary` | APSAC / Revenue Dept | `district_code`, `district_name`, `crs` | Polygon / MultiPolygon |
| `mandal_boundary` | APSAC / Revenue Dept | `mandal_code`, `mandal_name`, `district` | Polygon / MultiPolygon |
| `village_boundary` | Revenue / Panchayat Raj | `village_code`, `village_name`, `mandal` | Polygon / MultiPolygon |
| `power_infrastructure` | APTRANSCO / APEPDCL / APSPDCL / APCPDCL | `id`, `name`, voltage/kVA `capacity`, `criticality`, `backup_cap_hours`, feeder topology | Point / LineString |
| `water_infrastructure` | Municipal Admin (CDMA) / RWS&S | `id`, `name`, MLD `capacity`, pump power dependency, `backup_cap_hours` | Point / LineString |
| `medical_facility` | Health, Medical & Family Welfare Dept | `id`, `name`, bed/ICU capacity, diesel autonomy hrs, `criticality` | Point |
| `telecom_infrastructure` | DoT / BSNL / Licensed TSPs | `id`, `name`, tower/exchange tier, battery backup hours | Point |
| `road_bridge` | Roads & Buildings (R&B) / NHAI / APSRTC | `id`, `name`, corridor/span type, elevation/flood clearance | Point / LineString |
| `shelter_evacuation` | APSDMA / District Collectorates | `id`, `name`, capacity, mandal, amenities | Point |
| `flood_inundation_zone` | CWC / Water Resources Dept / APSDMA | Zone name, return period (`100yr`, etc.), depth range | Polygon |
| `cyclone_exposure_zone` | IMD / INCOIS / APSDMA | Wind swath / storm surge reach km, timestamp, bulletin ID | Polygon |

---

## 2. Supported & Target Geospatial Formats
- **Implemented & Verified Today (`app/core/gis_ingestion.py` & `app/routers/gis.py`):**
  - **GeoJSON (`FeatureCollection`):** Validated via `POST /api/v1/gis/validate` and registered via `POST /api/v1/gis/import/geojson`.
  - **Validated CSV:** Tabular infrastructure coordinates parsed via `POST /api/v1/gis/import/csv`.
- **Planned Pilot Conversion Formats (`GDAL/Fiona/Rasterio` ETL pre-step):**
  - **GeoPackage (`.gpkg`)** & **ESRI Shapefile (`.shp/.dbf/.prj`)** reprojected to `EPSG:4326` prior to ingestion.
  - **GeoTIFF (`.tif`)** flood depth / surge elevation rasters sampled into flood zone polygons or asset depth intersections.

---

## 3. Data Validation, CRS & Provenance Controls Implemented
Every import payload executed through `validate_geojson_payload()` enforces:
1. **Coordinate Reference System Verification:** Rejects payloads not normalized to WGS84 (`EPSG:4326` / `OGC:CRS84`) with HTTP `422`.
2. **Coordinate Validity & Bounds:** Rejects `null`, `NaN`, or out-of-range coordinates outside `[-90..90, -180..180]`, and flags warnings for features outside Andhra Pradesh spatial extent (`[12.50..19.30°N, 76.60..84.90°E]`).
3. **Mandatory Attribute & Sector Checks:** Enforces non-empty `name`, valid sector (`PWR`, `WTR`, `MED`, `TEL`, `TRN`, `ADMIN`, `HAZARD`), and integer `criticality` bounds `[1..5]`.
4. **Duplicate & Coincident Detection:** Rejects duplicate `feature_id` entries within a dataset (`422`) and warns when distinct Point assets sit within `< 0.0001°` (~11 m).
5. **Provenance & Dataset Versioning:** Persists `dataset_name`, `source_department`, `dataset_version`, `crs`, `validation_status`, `created_by`, and UTC timestamp inside `gis_datasets`, cleanly isolated from synthetic baseline tables (`assets`).

---

## 4. Sample Ingestion Templates
Ready-to-inspect synthetic templates are served directly from:
- `GET /api/v1/gis/template/geojson`
- `GET /api/v1/gis/template/csv`
- File template: `docs/apsdma/templates/ap_infrastructure_template.geojson`

PostgreSQL/PostGIS pilot DDL schema with `GEOMETRY(Point, 4326)` and `GIST` spatial indexes is provided in `app/migrations/001_postgis_schema.sql`.
