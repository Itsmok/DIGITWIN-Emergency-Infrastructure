"""
DIGITWIN: GIS-to-Twin Workspace Activation & Calibration Adapter (Phase 2 M2.5 / Roadmap T3.2)

Couples validated geospatial datasets stored in `gis_datasets` / `imported_features`
into runnable digital twin asset graphs and hazard overlays while strictly enforcing
provenance separation:
- Authorized external agency data (`imported_external_layer`)
- Synthetic demonstration / template data (`synthetic_demo_template`)
- Explicit separation of spatial proximity suggestions (`dependency_basis="spatial_proximity_heuristic"`)
  from engineer-verified dependency attributes (`dependency_basis="explicit_department_record"`).

Never fabricates physical infrastructure coordinates, utility feeders, or official calibration claims.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple

from app.core.graph_engine import CascadeSimulationEngine, classify_edge_service
from app.core.spatial_hazard import haversine_distance_m, point_intersects_geojson

INFRA_SECTORS = ("PWR", "WTR", "MED", "TEL", "TRN")
HAZARD_LAYER_TYPES = ("flood_inundation_zone", "cyclone_exposure_zone", "disaster_prone_zone")


def _safe_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        v = float(val)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def _normalize_backup_hours(props: Dict[str, Any]) -> Tuple[int, str]:
    """Normalizes backup capacity hours (from hours or minutes) without inventing missing calibration."""
    if props.get("backup_cap_hours") is not None:
        v = _safe_float(props.get("backup_cap_hours"))
        if v is not None and v >= 0:
            return int(round(v)), "declared_hours"
    if props.get("backup_minutes") is not None:
        v = _safe_float(props.get("backup_minutes"))
        if v is not None and v >= 0:
            return int(round(v / 60.0)), "converted_from_minutes"
    return 0, "unspecified_default_zero"


def _normalize_repair_hours(props: Dict[str, Any], sector: str) -> Tuple[int, str]:
    if props.get("repair_time_hrs") is not None:
        v = _safe_float(props.get("repair_time_hrs"))
        if v is not None and v >= 1:
            return int(round(v)), "declared_mttr_hours"
    if props.get("repair_time_minutes") is not None:
        v = _safe_float(props.get("repair_time_minutes"))
        if v is not None and v >= 1:
            return max(1, int(round(v / 60.0))), "converted_from_minutes"
    defaults = {"PWR": 6, "WTR": 5, "MED": 4, "TEL": 3, "TRN": 8}
    return defaults.get(sector, 4), "synthetic_sector_placeholder"


def _infer_proximity_edges_postgis(
    pg_conn: Any,
    dataset_ids: List[str],
    infra_nodes: List[Dict[str, Any]],
    radius_km: float,
) -> List[Dict[str, Any]]:
    """Queries PostGIS ST_DWithin on geography spheroid to link nearby dependent infrastructure."""
    if not pg_conn or not getattr(pg_conn, "is_pg", False) or not dataset_ids:
        return []
    placeholders = ", ".join(["?"] * len(dataset_ids))
    radius_m = max(100.0, float(radius_km) * 1000.0)
    rows = pg_conn.execute(
        f"""
        SELECT a.feature_id AS src_id, a.sector AS src_sector,
               b.feature_id AS dst_id, b.sector AS dst_sector,
               ST_Distance(a.geom::geography, b.geom::geography) AS dist_m
        FROM imported_features a
        JOIN imported_features b
          ON a.feature_id <> b.feature_id
        WHERE a.dataset_id IN ({placeholders})
          AND b.dataset_id IN ({placeholders})
          AND ST_DWithin(a.geom::geography, b.geom::geography, ?)
        ORDER BY a.feature_id, b.feature_id
        """,
        tuple(dataset_ids) + tuple(dataset_ids) + (radius_m,),
    ).fetchall()

    by_id = {n["id"]: n for n in infra_nodes}
    edges: List[Dict[str, Any]] = []
    seen = set()
    for r in rows:
        u, v = r["src_id"], r["dst_id"]
        if u not in by_id or v not in by_id:
            continue
        if _should_link_sectors(r["src_sector"], r["dst_sector"]):
            key = (u, v)
            if key not in seen:
                seen.add(key)
                dist_km = float(r["dist_m"]) / 1000.0
                weight = round(max(0.4, min(1.0, 1.0 - 0.1 * (dist_km / max(1.0, radius_km)))), 3)
                edges.append({
                    "from_asset_id": u,
                    "to_asset_id": v,
                    "dependency_type": "Access Corridor (Spatial)" if r["src_sector"] == "TRN" else f"{r['src_sector']} Spatial Proximity Feed",
                    "weight": weight,
                    "service_class": "ACCESS" if r["src_sector"] == "TRN" else r["src_sector"],
                    "dependency_basis": "spatial_proximity_heuristic_postgis_st_dwithin",
                })
    return edges


def _should_link_sectors(src_sector: str, dst_sector: str) -> bool:
    """Directed engineering hierarchy avoiding artificial loops when proximity-linking."""
    rules = {
        "PWR": ("WTR", "MED", "TEL"),
        "WTR": ("MED",),
        "TEL": ("PWR", "WTR", "MED"),
        "TRN": ("PWR", "WTR", "MED"),
    }
    return dst_sector in rules.get(src_sector, ())


def _infer_proximity_edges_python(
    infra_nodes: List[Dict[str, Any]],
    radius_km: float,
) -> List[Dict[str, Any]]:
    radius_m = max(100.0, float(radius_km) * 1000.0)
    ordered = sorted(infra_nodes, key=lambda n: n["id"])
    edges: List[Dict[str, Any]] = []
    for u in ordered:
        for v in ordered:
            if u["id"] == v["id"] or not _should_link_sectors(u["sector"], v["sector"]):
                continue
            dist_m = haversine_distance_m(u["lat"], u["lng"], v["lat"], v["lng"])
            if dist_m <= radius_m:
                dist_km = dist_m / 1000.0
                weight = round(max(0.4, min(1.0, 1.0 - 0.1 * (dist_km / max(1.0, radius_km)))), 3)
                edges.append({
                    "from_asset_id": u["id"],
                    "to_asset_id": v["id"],
                    "dependency_type": "Access Corridor (Spatial)" if u["sector"] == "TRN" else f"{u['sector']} Spatial Proximity Feed",
                    "weight": weight,
                    "service_class": "ACCESS" if u["sector"] == "TRN" else u["sector"],
                    "dependency_basis": "spatial_proximity_heuristic_haversine",
                })
    return edges


def evaluate_physical_fragility_if_supplied(
    assets: List[Dict[str, Any]],
    hazard_features: List[Dict[str, Any]],
    exposed_ids: Iterable[str],
    hazard_wind_kmph: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Applies depth-above-plinth or wind-design fragility checks ONLY when both hazard metric
    (depth_m / wind_gust_kmph) AND asset threshold (plinth_elevation_m + flood_failure_depth_m /
    wind_design_kmph) are explicitly supplied. Never fabricates missing thresholds.
    """
    exposed_set = set(exposed_ids)
    max_depth_m: Optional[float] = None
    max_wind_kmph: Optional[float] = _safe_float(hazard_wind_kmph)

    poly_hazards = [
        hf for hf in hazard_features
        if (hf.get("geometry") or {}).get("type") in ("Polygon", "MultiPolygon")
    ]
    non_poly_depth: Optional[float] = None
    non_poly_wind: Optional[float] = _safe_float(hazard_wind_kmph)

    for hf in hazard_features:
        props = hf.get("properties") or {}
        d = _safe_float(props.get("depth_m") or props.get("depth_max_m"))
        w = _safe_float(props.get("wind_gust_kmph"))
        if d is not None:
            max_depth_m = d if max_depth_m is None else max(max_depth_m, d)
            if (hf.get("geometry") or {}).get("type") not in ("Polygon", "MultiPolygon"):
                non_poly_depth = d if non_poly_depth is None else max(non_poly_depth, d)
        if w is not None:
            max_wind_kmph = w if max_wind_kmph is None else max(max_wind_kmph, w)
            if (hf.get("geometry") or {}).get("type") not in ("Polygon", "MultiPolygon"):
                non_poly_wind = w if non_poly_wind is None else max(non_poly_wind, w)

    calibrated_shock_ids: List[str] = []
    calibrated_surviving_ids: List[str] = []
    uncalibrated_exposed_ids: List[str] = []

    for a in assets:
        aid = a["id"]
        if aid not in exposed_set:
            continue
        plinth = _safe_float(a.get("plinth_elevation_m"))
        fail_depth = _safe_float(a.get("flood_failure_depth_m"))
        wind_limit = _safe_float(a.get("wind_design_kmph"))

        local_depth = non_poly_depth
        local_wind = non_poly_wind
        lat_f, lng_f = _safe_float(a.get("lat")), _safe_float(a.get("lng"))
        if lat_f is not None and lng_f is not None:
            for hf in poly_hazards:
                if point_intersects_geojson(lat_f, lng_f, hf):
                    props = hf.get("properties") or {}
                    d = _safe_float(props.get("depth_m") or props.get("depth_max_m"))
                    w = _safe_float(props.get("wind_gust_kmph"))
                    if d is not None:
                        local_depth = d if local_depth is None else max(local_depth, d)
                    if w is not None:
                        local_wind = w if local_wind is None else max(local_wind, w)

        matched_rule = False
        failed = False
        if local_depth is not None and plinth is not None and fail_depth is not None:
            matched_rule = True
            if (local_depth - plinth) >= fail_depth:
                failed = True
        if local_wind is not None and wind_limit is not None:
            matched_rule = True
            if local_wind >= wind_limit:
                failed = True

        if not matched_rule:
            uncalibrated_exposed_ids.append(aid)
        elif failed:
            calibrated_shock_ids.append(aid)
        else:
            calibrated_surviving_ids.append(aid)

    return {
        "max_hazard_depth_m": max_depth_m,
        "max_hazard_wind_kmph": max_wind_kmph,
        "calibrated_shock_ids": sorted(calibrated_shock_ids),
        "calibrated_surviving_ids": sorted(calibrated_surviving_ids),
        "uncalibrated_exposed_ids": sorted(uncalibrated_exposed_ids),
    }


def build_workspace_from_gis_datasets(
    datasets: List[Dict[str, Any]],
    features: List[Dict[str, Any]],
    auto_infer_proximity_edges: bool = False,
    link_radius_km: float = 5.0,
    pg_conn: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Converts validated GIS datasets and imported_features into a runnable digital twin workspace
    (assets, directed dependency edges, optional GeoJSON hazard overlay, and strict provenance).
    """
    ds_map = {d["id"]: d for d in datasets}
    infra_assets: List[Dict[str, Any]] = []
    hazard_features_out: List[Dict[str, Any]] = []
    explicit_edges: List[Dict[str, Any]] = []
    provenance_records: List[Dict[str, Any]] = []
    calibration_notes: List[str] = []

    for d in datasets:
        prov = d.get("provenance") or {}
        is_template = bool(prov.get("is_authorized_demo_template", False)) and (
            "[DEMO]" in d.get("dataset_name", "") or "template" in d.get("source_department", "").lower()
        )
        provenance_records.append({
            "dataset_id": d["id"],
            "dataset_name": d.get("dataset_name"),
            "source_department": d.get("source_department"),
            "dataset_version": d.get("dataset_version"),
            "layer_type": d.get("layer_type"),
            "crs": d.get("crs", "EPSG:4326"),
            "provenance_tier": "synthetic_demo_template" if is_template else "imported_external_layer",
        })

    for feat in features:
        ds = ds_map.get(feat.get("dataset_id"), {})
        props = feat.get("properties") or {}
        sector = str(feat.get("sector") or "ADMIN").upper()
        ltype = str(feat.get("layer_type") or "")

        if ltype in HAZARD_LAYER_TYPES or sector == "HAZARD":
            geom = feat.get("geojson_geometry") or {}
            if geom.get("type") in ("Polygon", "MultiPolygon"):
                hazard_features_out.append({
                    "type": "Feature",
                    "id": feat.get("feature_id"),
                    "properties": dict(props, name=feat.get("name"), layer_type=ltype),
                    "geometry": geom,
                })
            continue

        if sector not in INFRA_SECTORS:
            continue

        bk_hrs, bk_basis = _normalize_backup_hours(props)
        rep_hrs, rep_basis = _normalize_repair_hours(props, sector)
        rep_cost = int(round(_safe_float(props.get("repair_cost")) or (40 + int(feat.get("criticality", 3)) * 10)))
        if bk_basis == "unspecified_default_zero" or rep_basis == "synthetic_sector_placeholder":
            calibration_notes.append(f"{feat['feature_id']}: backup={bk_basis}, mttr={rep_basis}")

        region_token = str(feat.get("district") or feat.get("mandal") or ds.get("dataset_name") or "pilot_gis").strip().lower()

        asset_obj = {
            "id": str(feat["feature_id"]),
            "name": str(feat["name"]),
            "sector": sector,
            "lat": float(feat["lat"]),
            "lng": float(feat["lng"]),
            "region": region_token,
            "district": feat.get("district", ""),
            "mandal": feat.get("mandal", ""),
            "status": "operational",
            "operational_capacity": 100.0,
            "criticality": int(feat.get("criticality", 3)),
            "backup_cap_hours": bk_hrs,
            "backup_hours_left": bk_hrs,
            "repair_time_hrs": rep_hrs,
            "repair_cost": rep_cost,
            "capacity": str(props.get("capacity") or "Department Supplied Layer"),
            "downstream_benefit": str(props.get("downstream_benefit") or f"Imported from {ds.get('source_department', 'Department GIS')}"),
            "plinth_elevation_m": _safe_float(props.get("plinth_elevation_m")),
            "flood_failure_depth_m": _safe_float(props.get("flood_failure_depth_m")),
            "wind_design_kmph": _safe_float(props.get("wind_design_kmph")),
            "dataset_id": feat.get("dataset_id"),
            "source_department": ds.get("source_department", "External"),
        }
        infra_assets.append(asset_obj)

        deps = props.get("depends_on") or []
        if isinstance(deps, str):
            deps = [x.strip() for x in deps.split(",") if x.strip()]
        for d_item in deps:
            if isinstance(d_item, dict):
                src_id = str(d_item.get("from_asset_id") or d_item.get("id") or "").strip()
                dep_type = str(d_item.get("dependency_type") or "Department Dependency")
                weight = float(d_item.get("weight", 1.0))
                s_cls = d_item.get("service_class")
            else:
                src_id = str(d_item).strip()
                dep_type = "Department Dependency"
                weight = 1.0
                s_cls = None
            if src_id and src_id != asset_obj["id"]:
                explicit_edges.append({
                    "from_asset_id": src_id,
                    "to_asset_id": asset_obj["id"],
                    "dependency_type": dep_type,
                    "weight": max(0.1, min(1.0, weight)),
                    "service_class": s_cls,
                    "dependency_basis": "explicit_department_record",
                })

    asset_id_set = {a["id"] for a in infra_assets}
    valid_explicit_edges = [
        e for e in explicit_edges
        if e["from_asset_id"] in asset_id_set and e["to_asset_id"] in asset_id_set
    ]

    derived_edges: List[Dict[str, Any]] = []
    if auto_infer_proximity_edges and len(infra_assets) >= 2:
        if pg_conn is not None and getattr(pg_conn, "is_pg", False):
            derived_edges = _infer_proximity_edges_postgis(
                pg_conn, [d["id"] for d in datasets], infra_assets, link_radius_km
            )
        else:
            derived_edges = _infer_proximity_edges_python(infra_assets, link_radius_km)

        existing_pairs = {(e["from_asset_id"], e["to_asset_id"]) for e in valid_explicit_edges}
        derived_edges = [e for e in derived_edges if (e["from_asset_id"], e["to_asset_id"]) not in existing_pairs]

    all_edges = valid_explicit_edges + derived_edges
    sector_by_id = {a["id"]: a["sector"] for a in infra_assets}
    for e in all_edges:
        if not e.get("service_class"):
            e["service_class"] = classify_edge_service(
                from_sector=sector_by_id.get(e["from_asset_id"]),
                dependency_type=e.get("dependency_type"),
            )

    hazard_fc = (
        {"type": "FeatureCollection", "features": hazard_features_out}
        if hazard_features_out
        else None
    )

    return {
        "assets": infra_assets,
        "edges": all_edges,
        "explicit_edge_count": len(valid_explicit_edges),
        "proximity_edge_count": len(derived_edges),
        "hazard_geojson": hazard_fc,
        "hazard_features": hazard_features_out,
        "provenance_records": provenance_records,
        "calibration_gaps": calibration_notes[:25],
    }
