"""
DIGITWIN: Andhra Pradesh GIS Data Ingestion, Validation & Provenance Engine
Validates authorized department GeoJSON & CSV spatial layers before registration:
- CRS verification (EPSG:4326 / WGS84)
- Coordinate bounds & Andhra Pradesh spatial extent checks
- Duplicate feature ID & spatial coincidence detection
- Mandatory attribute & supported layer schema validation
- Full dataset provenance & versioning metadata tracking
"""

import csv
import io
import math
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from app.core.spatial_hazard import representative_point_on_surface, validate_geojson_geometry

SUPPORTED_LAYER_TYPES = (
    "district_boundary",
    "mandal_boundary",
    "village_boundary",
    "road_bridge",
    "power_infrastructure",
    "medical_facility",
    "water_infrastructure",
    "telecom_infrastructure",
    "shelter_evacuation",
    "disaster_prone_zone",
    "flood_inundation_zone",
    "cyclone_exposure_zone",
)

SUPPORTED_SECTORS = ("PWR", "WTR", "MED", "TEL", "TRN", "ADMIN", "HAZARD")

# Approximate Andhra Pradesh geographic bounding box (for plausibility warnings)
AP_LAT_MIN, AP_LAT_MAX = 12.50, 19.30
AP_LNG_MIN, AP_LNG_MAX = 76.60, 84.90
MAX_GIS_FEATURES = 5000
MAX_CSV_BYTES = 2_000_000


def _centroid_from_geometry(geometry: Dict[str, Any]) -> Tuple[Optional[float], Optional[float], str]:
    """Returns representative [lat, lng] using ST_PointOnSurface-equivalent interior point logic."""
    return representative_point_on_surface(geometry)


def validate_crs(crs_value: Optional[str]) -> Tuple[bool, str]:
    """Validates that coordinates are supplied in WGS84 / EPSG:4326."""
    normalized = (crs_value or "EPSG:4326").strip().upper()
    accepted = ("EPSG:4326", "WGS84", "OGC:CRS84", "URN:OGC:DEF:CRS:OGC:1.3:CRS84", "4326")
    if normalized in accepted:
        return True, "EPSG:4326"
    return False, normalized


def validate_geojson_payload(
    geojson_obj: Dict[str, Any],
    dataset_name: str,
    source_department: str,
    dataset_version: str,
    layer_type: str,
    crs: str = "EPSG:4326",
) -> Dict[str, Any]:
    """Validates a GeoJSON FeatureCollection and returns structured validation diagnostics."""
    errors: List[str] = []
    warnings: List[str] = []
    valid_features: List[Dict[str, Any]] = []

    crs_ok, norm_crs = validate_crs(crs)
    if not crs_ok:
        errors.append(f"Unsupported CRS '{crs}'. Authorized ingestion requires WGS84 / EPSG:4326 reprojection before import.")

    if layer_type not in SUPPORTED_LAYER_TYPES:
        errors.append(f"Unsupported layer_type '{layer_type}'. Allowed: {', '.join(SUPPORTED_LAYER_TYPES)}")

    if not isinstance(geojson_obj, dict) or geojson_obj.get("type") != "FeatureCollection":
        errors.append("Payload must be a GeoJSON FeatureCollection.")
        return {
            "is_valid": False,
            "errors": errors,
            "warnings": warnings,
            "valid_features": [],
            "rejected_count": 0,
            "crs": norm_crs,
        }

    features = geojson_obj.get("features") or []
    if not isinstance(features, list) or len(features) == 0:
        errors.append("FeatureCollection contains zero features.")
    elif len(features) > MAX_GIS_FEATURES:
        errors.append(f"FeatureCollection exceeds safety limit of {MAX_GIS_FEATURES} features per import ({len(features)} provided).")
        return {
            "is_valid": False,
            "errors": errors,
            "warnings": warnings,
            "valid_features": [],
            "rejected_count": len(features),
            "crs": norm_crs,
        }

    seen_ids = set()
    # O(N) spatial grid index (~11m buckets at 1e-4 deg) prevents O(N^2) CPU stall on large datasets
    grid_buckets: Dict[Tuple[int, int], List[Tuple[str, float, float]]] = {}
    rejected_count = 0

    for idx, feat in enumerate(features):
        if not isinstance(feat, dict) or feat.get("type") != "Feature":
            rejected_count += 1
            errors.append(f"Feature[{idx}]: Invalid GeoJSON Feature wrapper.")
            continue

        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        fid = str(feat.get("id") or props.get("feature_id") or props.get("id") or f"feat-{idx + 1}").strip()
        name = str(props.get("name") or "").strip()
        sector = str(props.get("sector") or "ADMIN").strip().upper()
        district = str(props.get("district") or "").strip()
        mandal = str(props.get("mandal") or "").strip()

        if not name:
            rejected_count += 1
            errors.append(f"Feature[{idx}] ({fid}): Missing mandatory attribute 'name'.")
            continue

        if sector not in SUPPORTED_SECTORS:
            rejected_count += 1
            errors.append(f"Feature[{idx}] ({fid}): Unsupported sector '{sector}'.")
            continue

        geom_ok, geom_err = validate_geojson_geometry(geom)
        if not geom_ok:
            rejected_count += 1
            errors.append(f"Feature[{idx}] ({fid}): {geom_err}")
            continue

        lat, lng, gtype = _centroid_from_geometry(geom)
        if lat is None or lng is None or math.isnan(lat) or math.isnan(lng) or math.isinf(lat) or math.isinf(lng):
            rejected_count += 1
            errors.append(f"Feature[{idx}] ({fid}): Missing or non-numeric geometry coordinates.")
            continue

        if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
            rejected_count += 1
            errors.append(f"Feature[{idx}] ({fid}): Coordinates ({lat}, {lng}) outside valid WGS84 bounds.")
            continue

        if fid in seen_ids:
            rejected_count += 1
            errors.append(f"Feature[{idx}] ({fid}): Duplicate feature_id '{fid}' within dataset.")
            continue
        seen_ids.add(fid)

        bx, by = int(math.floor(lat * 10000)), int(math.floor(lng * 10000))
        if gtype == "Point":
            cell_list = grid_buckets.setdefault((bx, by), [])
            matched = False
            for dx in (-1, 0, 1):
                if matched:
                    break
                for dy in (-1, 0, 1):
                    for prev_id, plat, plng in grid_buckets.get((bx + dx, by + dy), ()):
                        if abs(plat - lat) < 1e-4 and abs(plng - lng) < 1e-4:
                            if len(warnings) < 50:
                                warnings.append(f"Feature '{fid}' shares near-coincident coordinates (<11m) with '{prev_id}'.")
                            matched = True
                            break
            if len(cell_list) < 2:
                cell_list.append((fid, lat, lng))

        if not (AP_LAT_MIN <= lat <= AP_LAT_MAX and AP_LNG_MIN <= lng <= AP_LNG_MAX):
            warnings.append(f"Feature '{fid}' ({lat:.4f}, {lng:.4f}) falls outside standard Andhra Pradesh bounds.")

        crit = int(props.get("criticality", 3)) if str(props.get("criticality", "3")).isdigit() else 3
        crit = max(1, min(5, crit))

        valid_features.append({
            "feature_id": fid,
            "name": name,
            "layer_type": layer_type,
            "sector": sector,
            "district": district,
            "mandal": mandal,
            "geometry_type": gtype or "Point",
            "lat": round(lat, 6),
            "lng": round(lng, 6),
            "geojson_geometry": geom,
            "properties": props,
            "criticality": crit,
        })

    is_demo_or_template = (
        "[DEMO]" in (dataset_name or "").upper()
        or "[TEMPLATE]" in (dataset_name or "").upper()
        or "SYNTHETIC" in (dataset_name or "").upper()
        or "TEMPLATE" in (source_department or "").upper()
        or "SYNTHETIC" in (source_department or "").upper()
    )

    return {
        "is_valid": len(errors) == 0 and len(valid_features) > 0,
        "errors": errors,
        "warnings": warnings,
        "valid_features": valid_features,
        "rejected_count": rejected_count,
        "crs": norm_crs,
        "suggested_dataset_id": f"ds-{uuid.uuid4().hex[:10]}",
        "provenance": {
            "dataset_name": dataset_name,
            "source_department": source_department,
            "dataset_version": dataset_version,
            "layer_type": layer_type,
            "crs": norm_crs,
            "districts": sorted({f["district"] for f in valid_features if f.get("district")}),
            "validated_at_utc": datetime.now(timezone.utc).isoformat(),
            "is_authorized_demo_template": is_demo_or_template,
        },
    }


def _csv_float(val: Any) -> Optional[float]:
    if val is None or str(val).strip() == "":
        return None
    try:
        v = float(str(val).strip())
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def csv_to_geojson_collection(csv_text: str) -> Dict[str, Any]:
    """Converts validated tabular CSV rows (lat/lng, optional backup/MTTR/fragility/dependency columns) into GeoJSON."""
    reader = csv.DictReader(io.StringIO(csv_text))
    features = []
    for row in reader:
        lat_raw = row.get("lat") or row.get("latitude")
        lng_raw = row.get("lng") or row.get("lon") or row.get("longitude")
        try:
            coords = [float(lng_raw), float(lat_raw)] if lat_raw not in (None, "") and lng_raw not in (None, "") else []
        except (TypeError, ValueError):
            coords = []

        props: Dict[str, Any] = {
            "name": row.get("name", ""),
            "sector": row.get("sector", "ADMIN"),
            "district": row.get("district", ""),
            "mandal": row.get("mandal", ""),
            "criticality": row.get("criticality", 3),
            "capacity": row.get("capacity", ""),
        }
        if (bh := _csv_float(row.get("backup_cap_hours"))) is not None:
            props["backup_cap_hours"] = bh
        elif (bm := _csv_float(row.get("backup_minutes"))) is not None:
            props["backup_cap_hours"] = round(bm / 60.0, 2)

        if (rh := _csv_float(row.get("repair_time_hrs"))) is not None:
            props["repair_time_hrs"] = rh
        elif (rm := _csv_float(row.get("repair_time_minutes"))) is not None:
            props["repair_time_hrs"] = max(1, round(rm / 60.0))

        for num_col in ("plinth_elevation_m", "flood_failure_depth_m", "wind_design_kmph", "depth_m", "wind_gust_kmph", "repair_cost"):
            if (val := _csv_float(row.get(num_col))) is not None:
                props[num_col] = val

        if row.get("depends_on") not in (None, ""):
            props["depends_on"] = str(row["depends_on"]).strip()

        features.append({
            "type": "Feature",
            "id": row.get("feature_id") or row.get("id") or "",
            "properties": props,
            "geometry": {
                "type": "Point",
                "coordinates": coords,
            },
        })
    return {"type": "FeatureCollection", "features": features}
