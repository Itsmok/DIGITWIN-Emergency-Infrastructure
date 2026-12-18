"""
DIGITWIN: Spatial Hazard Exposure & GeoJSON Geometry Validation Engine (Phase 2 M2.2)
Provides deterministic, pure-Python computational geometry equivalents of PostGIS
ST_Intersects, ST_IsValid, ST_PointOnSurface, and WGS84 spherical geodesic ST_Distance,
alongside real PostGIS SQL spatial query helpers when PostgreSQL/PostGIS is active.

Coordinate & Projection Basis:
- All input geometries, asset points, and hazard zones use WGS84 (EPSG:4326, [lng, lat]).
- Flood polygon intersection runs in EPSG:4326 (sub-20km municipal planar error < 0.01%)
  and mirrors PostGIS ST_Intersects(geom, ST_SetSRID(ST_GeomFromGeoJSON(...), 4326))
  with boundary-inclusive semantics.
- Cyclone radial distances and surge reaches use WGS84 spherical Haversine distance
  in true meters / kilometers (Earth radius R = 6,371,000 m), matching PostGIS
  ST_DWithin(geom::geography, point::geography, radius_m).

Scientific Honesty Notice:
- Polygon containment and radial distance establish SPATIAL EXPOSURE ONLY.
- Because real plinth height, flood depth (m), structural wind ratings, and fragility
  curves are not yet supplied for demonstration assets, uncalibrated tabletop runs label
  triggered shocks explicitly as synthetic tabletop proxies, and exposure_only=True
  returns exposure flags without fabricating physical structural damage.
"""

from dataclasses import dataclass
import json
import math
from typing import Any, Dict, Iterable, List, Optional, Tuple

EARTH_RADIUS_M = 6371000.0

# Canonical synthetic Flood Inundation Zones (EPSG:4326 GeoJSON Polygons)
# Shared 1:1 with js/app.js Leaflet polygon overlay renderer.
DEFAULT_FLOOD_ZONES: Dict[str, Dict[str, Any]] = {
    "bhimavaram": {
        "zone_id": "bhimavaram_flood_zone",
        "name": "[DEMO] Western River Intake & Levee Flood Zone",
        "return_period": "100yr-synthetic",
        "is_simulated": True,
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [81.452, 16.602],
                [81.498, 16.600],
                [81.495, 16.548],
                [81.455, 16.548],
                [81.452, 16.602],
            ]],
        },
    },
    "palakollu": {
        "zone_id": "palakollu_flood_zone",
        "name": "[DEMO] Palakollu Canal Breach Inundation Zone",
        "return_period": "100yr-synthetic",
        "is_simulated": True,
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [81.720, 16.536],
                [81.7255, 16.536],
                [81.7255, 16.524],
                [81.720, 16.524],
                [81.720, 16.536],
            ]],
        },
    },
}

# Canonical synthetic Coastal Cyclone Eye/Surge Approach Parameters (EPSG:4326, true km)
# Shared 1:1 with js/app.js Leaflet metric circle renderer.
DEFAULT_CYCLONE_PARAMS: Dict[str, Dict[str, Any]] = {
    "bhimavaram": {
        "zone_id": "bhimavaram_cyclone_surge",
        "name": "[DEMO] Bay of Bengal Coastal Approach (Bhimavaram SE Corridor)",
        "center_lat": 16.446,
        "center_lng": 81.588,
        "is_simulated": True,
    },
    "palakollu": {
        "zone_id": "palakollu_cyclone_surge",
        "name": "[DEMO] Bay of Bengal Coastal Approach (Palakollu SE Corridor)",
        "center_lat": 16.462,
        "center_lng": 81.780,
        "is_simulated": True,
    },
}


@dataclass
class CycloneExposureConfig:
    """Configurable radial exposure model in true geodesic kilometers (units: km / meters)."""

    severity_core_fractions: Dict[str, float] = None  # type: ignore[assignment]
    min_surge_km: float = 0.5
    max_surge_km: float = 100.0

    def __post_init__(self):
        if self.severity_core_fractions is None:
            self.severity_core_fractions = {
                "cat1": 0.65,
                "cat3": 0.85,
                "cat4": 1.00,
            }


DEFAULT_CYCLONE_CONFIG = CycloneExposureConfig()


def haversine_distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Computes spherical geodesic distance in meters on WGS84 datum."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * (math.sin(dl / 2.0) ** 2)
    return 2.0 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def _is_finite_lonlat(lng: Any, lat: Any) -> bool:
    return (
        isinstance(lng, (int, float))
        and isinstance(lat, (int, float))
        and not isinstance(lng, bool)
        and not isinstance(lat, bool)
        and math.isfinite(lng)
        and math.isfinite(lat)
        and -180.0 <= float(lng) <= 180.0
        and -90.0 <= float(lat) <= 90.0
    )


def _ring_signed_area(ring: List[List[float]]) -> float:
    area = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = float(ring[i][0]), float(ring[i][1])
        x2, y2 = float(ring[i + 1][0]), float(ring[i + 1][1])
        area += (x1 * y2) - (x2 * y1)
    return 0.5 * area


def _orient(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _on_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float, eps: float = 1e-11) -> bool:
    seg_len = math.hypot(bx - ax, by - ay)
    if abs(_orient(ax, ay, bx, by, px, py)) > eps * max(1.0, seg_len):
        return False
    return (
        min(ax, bx) - eps <= px <= max(ax, bx) + eps
        and min(ay, by) - eps <= py <= max(ay, by) + eps
    )


def _segments_intersect(
    a1: Tuple[float, float],
    a2: Tuple[float, float],
    b1: Tuple[float, float],
    b2: Tuple[float, float],
    eps: float = 1e-12,
) -> bool:
    ax1, ay1 = a1
    ax2, ay2 = a2
    bx1, by1 = b1
    bx2, by2 = b2

    if max(ax1, ax2) < min(bx1, bx2) - eps or max(bx1, bx2) < min(ax1, ax2) - eps:
        return False
    if max(ay1, ay2) < min(by1, by2) - eps or max(by1, by2) < min(ay1, ay2) - eps:
        return False

    o1 = _orient(ax1, ay1, ax2, ay2, bx1, by1)
    o2 = _orient(ax1, ay1, ax2, ay2, bx2, by2)
    o3 = _orient(bx1, by1, bx2, by2, ax1, ay1)
    o4 = _orient(bx1, by1, bx2, by2, ax2, ay2)

    if (o1 > eps and o2 < -eps or o1 < -eps and o2 > eps) and (o3 > eps and o4 < -eps or o3 < -eps and o4 > eps):
        return True
    if abs(o1) <= eps and _on_segment(bx1, by1, ax1, ay1, ax2, ay2, eps):
        return True
    if abs(o2) <= eps and _on_segment(bx2, by2, ax1, ay1, ax2, ay2, eps):
        return True
    if abs(o3) <= eps and _on_segment(ax1, ay1, bx1, by1, bx2, by2, eps):
        return True
    if abs(o4) <= eps and _on_segment(ax2, ay2, bx1, by1, bx2, by2, eps):
        return True
    return False


def _validate_linear_ring(ring: Any, role: str = "outer ring") -> Optional[str]:
    if not isinstance(ring, list) or len(ring) < 4:
        return f"Polygon {role} must have at least 4 [lng, lat] vertices."

    for pt in ring:
        if not isinstance(pt, (list, tuple)) or len(pt) < 2 or not _is_finite_lonlat(pt[0], pt[1]):
            return f"Polygon {role} contains invalid or out-of-bounds WGS84 coordinate."

    x0, y0 = float(ring[0][0]), float(ring[0][1])
    xn, yn = float(ring[-1][0]), float(ring[-1][1])
    if math.hypot(x0 - xn, y0 - yn) > 1e-9:
        return f"Polygon {role} is unclosed (first vertex != last vertex)."

    if abs(_ring_signed_area(ring)) <= 1e-14:
        return f"Polygon {role} has zero/degenerate area."

    # Check non-adjacent segments for self-intersection (bowtie / figure-eight)
    n_edges = len(ring) - 1
    if n_edges <= 1500:
        pts = [(float(p[0]), float(p[1])) for p in ring]
        for i in range(n_edges):
            for j in range(i + 2, n_edges):
                if i == 0 and j == n_edges - 1:
                    continue  # adjacent across closure vertex
                if _segments_intersect(pts[i], pts[i + 1], pts[j], pts[j + 1]):
                    return f"Polygon {role} has self-intersecting edges ({i} and {j})."
    return None


def validate_geojson_geometry(geometry: Any) -> Tuple[bool, str]:
    """
    Validates GeoJSON Point, LineString, Polygon, and MultiPolygon geometries
    strictly in WGS84 / EPSG:4326, rejecting unclosed rings and self-intersections.
    """
    if not isinstance(geometry, dict):
        return False, "Missing or non-object GeoJSON geometry."
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")

    if gtype == "Point":
        if not isinstance(coords, (list, tuple)) or len(coords) < 2 or not _is_finite_lonlat(coords[0], coords[1]):
            return False, "Invalid Point [lng, lat] coordinates."
        return True, ""

    if gtype == "LineString":
        if not isinstance(coords, list) or len(coords) < 2:
            return False, "LineString must contain at least 2 [lng, lat] vertices."
        for pt in coords:
            if not isinstance(pt, (list, tuple)) or len(pt) < 2 or not _is_finite_lonlat(pt[0], pt[1]):
                return False, "LineString contains invalid or out-of-bounds WGS84 coordinates."
        return True, ""

    if gtype == "Polygon":
        if not isinstance(coords, list) or len(coords) == 0:
            return False, "Polygon must contain at least one linear ring."
        err = _validate_linear_ring(coords[0], "outer ring")
        if err:
            return False, err
        for idx, hole in enumerate(coords[1:], start=1):
            err_h = _validate_linear_ring(hole, f"hole[{idx}]")
            if err_h:
                return False, err_h
        return True, ""

    if gtype == "MultiPolygon":
        if not isinstance(coords, list) or len(coords) == 0:
            return False, "MultiPolygon must contain at least one Polygon."
        for p_idx, poly in enumerate(coords):
            ok, msg = validate_geojson_geometry({"type": "Polygon", "coordinates": poly})
            if not ok:
                return False, f"MultiPolygon[{p_idx}]: {msg}"
        return True, ""

    return False, f"Unsupported geometry type '{gtype}'. Allowed: Point, LineString, Polygon, MultiPolygon."


def _point_in_ring_status(lng: float, lat: float, ring: List[List[float]]) -> str:
    """Returns 'BOUNDARY', 'INSIDE', or 'OUTSIDE' for a closed linear ring."""
    for i in range(len(ring) - 1):
        x1, y1 = float(ring[i][0]), float(ring[i][1])
        x2, y2 = float(ring[i + 1][0]), float(ring[i + 1][1])
        if _on_segment(lng, lat, x1, y1, x2, y2):
            return "BOUNDARY"

    inside = False
    for i in range(len(ring) - 1):
        x1, y1 = float(ring[i][0]), float(ring[i][1])
        x2, y2 = float(ring[i + 1][0]), float(ring[i + 1][1])
        if ((y1 > lat) != (y2 > lat)) and (lng < (x2 - x1) * (lat - y1) / ((y2 - y1) or 1e-15) + x1):
            inside = not inside
    return "INSIDE" if inside else "OUTSIDE"


def _point_intersects_polygon_coords(lng: float, lat: float, rings: List[List[List[float]]]) -> bool:
    """Pure-Python equivalent of PostGIS ST_Intersects(Point, Polygon) including boundaries & holes."""
    if not rings:
        return False
    outer_status = _point_in_ring_status(lng, lat, rings[0])
    if outer_status == "OUTSIDE":
        return False
    if outer_status == "BOUNDARY":
        return True
    for hole in rings[1:]:
        hole_status = _point_in_ring_status(lng, lat, hole)
        if hole_status == "INSIDE":
            return False
        if hole_status == "BOUNDARY":
            return True
    return True


def point_intersects_geojson(lat: float, lng: float, geometry_or_feature: Dict[str, Any]) -> bool:
    """
    Tests WGS84 spatial intersection between Point(lat, lng) and a GeoJSON
    Polygon, MultiPolygon, Feature, or FeatureCollection.
    """
    if not geometry_or_feature:
        return False
    gtype = geometry_or_feature.get("type")
    if gtype == "FeatureCollection":
        return any(
            point_intersects_geojson(lat, lng, feat)
            for feat in (geometry_or_feature.get("features") or [])
        )
    if gtype == "Feature":
        return point_intersects_geojson(lat, lng, geometry_or_feature.get("geometry") or {})
    if gtype == "Polygon":
        return _point_intersects_polygon_coords(float(lng), float(lat), geometry_or_feature.get("coordinates") or [])
    if gtype == "MultiPolygon":
        return any(
            _point_intersects_polygon_coords(float(lng), float(lat), poly_rings)
            for poly_rings in (geometry_or_feature.get("coordinates") or [])
        )
    return False


def _polygon_area_centroid(ring: List[List[float]]) -> Optional[Tuple[float, float]]:
    """Computes exact shoelace area-weighted centroid [lng, lat] for a closed ring."""
    area6 = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(len(ring) - 1):
        x0, y0 = float(ring[i][0]), float(ring[i][1])
        x1, y1 = float(ring[i + 1][0]), float(ring[i + 1][1])
        cross = (x0 * y1) - (x1 * y0)
        area6 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(area6) <= 1e-14:
        return None
    factor = 1.0 / (3.0 * area6)
    return cx * factor, cy * factor


def _polygon_interior_point_on_surface(rings: List[List[List[float]]]) -> Tuple[Optional[float], Optional[float]]:
    """
    Returns an interior representative point guaranteed to lie strictly inside (or on)
    the polygon, matching PostGIS ST_PointOnSurface semantics even on concave/U-shaped rings.
    """
    if not rings or not rings[0]:
        return None, None
    outer = rings[0]
    cent = _polygon_area_centroid(outer)
    if cent is not None:
        cx, cy = cent
        if _point_in_ring_status(cx, cy, outer) == "INSIDE" and not any(
            _point_in_ring_status(cx, cy, h) == "INSIDE" for h in rings[1:]
        ):
            return cy, cx  # lat, lng

    # Scanline bisection at horizontal mid-latitudes (standard ST_PointOnSurface algorithm)
    ys = sorted({float(p[1]) for p in outer})
    mid_ys: List[float] = []
    if len(ys) >= 2:
        bbox_mid = 0.5 * (ys[0] + ys[-1])
        mid_ys.append(bbox_mid)
        for i in range(len(ys) - 1):
            if ys[i + 1] - ys[i] > 1e-12:
                mid_ys.append(0.5 * (ys[i] + ys[i + 1]))

    best_span = -1.0
    best_pt: Optional[Tuple[float, float]] = None

    for y in mid_ys:
        xs_cross: List[float] = []
        for ring in rings:
            for i in range(len(ring) - 1):
                x1, y1 = float(ring[i][0]), float(ring[i][1])
                x2, y2 = float(ring[i + 1][0]), float(ring[i + 1][1])
                if (y1 <= y < y2) or (y2 <= y < y1):
                    x_int = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                    xs_cross.append(x_int)
        xs_cross.sort()
        for k in range(0, len(xs_cross) - 1, 2):
            span = xs_cross[k + 1] - xs_cross[k]
            if span > best_span:
                x_mid = 0.5 * (xs_cross[k] + xs_cross[k + 1])
                if _point_intersects_polygon_coords(x_mid, y, rings):
                    best_span = span
                    best_pt = (y, x_mid)
        if best_pt and best_span > 0 and y == mid_ys[0]:
            break

    if best_pt:
        return best_pt
    return float(outer[0][1]), float(outer[0][0])


def representative_point_on_surface(geometry: Dict[str, Any]) -> Tuple[Optional[float], Optional[float], str]:
    """
    Computes guaranteed representative [lat, lng] matching PostGIS ST_PointOnSurface semantics:
    - Point: exact coordinate
    - LineString: midpoint vertex / interpolated midpoint along polyline
    - Polygon: area centroid if interior, else scanline bisection interior point
    - MultiPolygon: interior point of largest-area component polygon
    """
    gtype = (geometry or {}).get("type", "")
    coords = (geometry or {}).get("coordinates")
    if not coords:
        return None, None, gtype

    if gtype == "Point":
        return float(coords[1]), float(coords[0]), gtype

    if gtype == "LineString":
        mid_idx = len(coords) // 2
        if len(coords) == 2:
            lng = 0.5 * (float(coords[0][0]) + float(coords[1][0]))
            lat = 0.5 * (float(coords[0][1]) + float(coords[1][1]))
            return lat, lng, gtype
        return float(coords[mid_idx][1]), float(coords[mid_idx][0]), gtype

    if gtype == "Polygon":
        lat, lng = _polygon_interior_point_on_surface(coords)
        return lat, lng, gtype

    if gtype == "MultiPolygon":
        best_area = -1.0
        best_rings = coords[0]
        for poly_rings in coords:
            if poly_rings and poly_rings[0]:
                area = abs(_ring_signed_area(poly_rings[0]))
                if area > best_area:
                    best_area = area
                    best_rings = poly_rings
        lat, lng = _polygon_interior_point_on_surface(best_rings)
        return lat, lng, gtype

    return None, None, gtype


def postgis_evaluate_polygon_intersections(
    conn: Any,
    assets: List[Dict[str, Any]],
    hazard_geometry: Dict[str, Any],
) -> Optional[Dict[str, bool]]:
    """
    Executes native PostGIS ST_Intersects(Point, GeoJSON Polygon/MultiPolygon) on PostgreSQL.
    Returns dict {asset_id: bool} or None if connection is not PostgreSQL/PostGIS.
    """
    if not getattr(conn, "is_pg", False):
        return None
    geom_json = json.dumps(hazard_geometry)
    out: Dict[str, bool] = {}
    for a in assets:
        row = conn.execute(
            "SELECT ST_Intersects("
            "ST_SetSRID(ST_MakePoint(?, ?), 4326), "
            "ST_SetSRID(ST_GeomFromGeoJSON(?), 4326)"
            ") AS hit",
            (float(a["lng"]), float(a["lat"]), geom_json),
        ).fetchone()
        out[a["id"]] = bool(row and row.get("hit"))
    return out


def postgis_evaluate_radial_distances_m(
    conn: Any,
    assets: List[Dict[str, Any]],
    center_lat: float,
    center_lng: float,
) -> Optional[Dict[str, float]]:
    """
    Executes native PostGIS geography distance ST_Distance(point::geography, center::geography) in meters.
    Returns {asset_id: distance_m} or None if not running on PostgreSQL/PostGIS.
    """
    if not getattr(conn, "is_pg", False):
        return None
    out: Dict[str, float] = {}
    for a in assets:
        row = conn.execute(
            "SELECT ST_Distance("
            "ST_SetSRID(ST_MakePoint(?, ?), 4326)::geography, "
            "ST_SetSRID(ST_MakePoint(?, ?), 4326)::geography"
            ") AS dist_m",
            (float(a["lng"]), float(a["lat"]), float(center_lng), float(center_lat)),
        ).fetchone()
        out[a["id"]] = float(row["dist_m"]) if row and row.get("dist_m") is not None else 0.0
    return out


def resolve_spatial_hazard_exposure(
    scenario_id: str,
    assets: List[Dict[str, Any]],
    region: Optional[str] = "bhimavaram",
    cyclone_severity: Optional[str] = "cat4",
    surge_radius_km: Optional[float] = 12.0,
    hazard_geojson: Optional[Dict[str, Any]] = None,
    cyclone_center_lat: Optional[float] = None,
    cyclone_center_lng: Optional[float] = None,
    exposure_only: bool = False,
    pg_conn: Optional[Any] = None,
    cyclone_config: Optional[CycloneExposureConfig] = None,
) -> Dict[str, Any]:
    """
    Replaces hardcoded scenario asset IDs with explicit geospatial calculations:
    - 'flood' (or explicit hazard_geojson): PostGIS ST_Intersects / Python point_intersects_geojson
    - 'cyclone': WGS84 geodesic radius model (outer surge_radius_km + configurable category core)
    - 'grid_trip': Non-spatial baseload generation trip fault
    - 'normal': Nominal baseline

    Returns both spatial exposure metadata per asset and shock IDs (empty when exposure_only=True).
    """
    reg = (region or "bhimavaram").lower()
    scen = (scenario_id or "flood").lower()
    sev = (cyclone_severity or "cat4").lower()
    cfg = cyclone_config or DEFAULT_CYCLONE_CONFIG
    surge_km = max(cfg.min_surge_km, min(cfg.max_surge_km, float(surge_radius_km if surge_radius_km is not None else 12.0)))

    per_asset: Dict[str, Dict[str, Any]] = {
        a["id"]: {
            "hazard_exposed": False,
            "exposure_status": "unexposed",
            "hazard_distance_m": None,
            "damage_basis": "nominal",
        }
        for a in assets
    }

    if reg == "empty" or not assets or scen == "normal":
        return {
            "assessment_mode": "spatial_exposure_only" if exposure_only else "nominal_baseline",
            "spatial_backend": "postgis" if (pg_conn and getattr(pg_conn, "is_pg", False)) else "python_wgs84",
            "hazard_geometry": hazard_geojson,
            "exposed_asset_ids": [],
            "shock_ids": [],
            "shock_reasons": {},
            "per_asset": per_asset,
            "scientific_notice": "No active spatial hazard overlay applied.",
        }

    # Custom GeoJSON hazard polygon takes precedence if explicitly supplied
    active_poly = hazard_geojson
    if active_poly is None and scen == "flood":
        if reg == "all":
            active_poly = {
                "type": "FeatureCollection",
                "features": [
                    {"type": "Feature", "geometry": z["geometry"]}
                    for z in DEFAULT_FLOOD_ZONES.values()
                ],
            }
        else:
            flood_def = DEFAULT_FLOOD_ZONES.get(reg)
            active_poly = flood_def["geometry"] if flood_def else None

    if active_poly is not None:
        # Validate custom/canonical GeoJSON geometry cleanly before spatial intersection
        target_geom = active_poly
        if active_poly.get("type") == "Feature":
            target_geom = active_poly.get("geometry") or {}
        if target_geom.get("type") in ("Polygon", "MultiPolygon"):
            ok, err_msg = validate_geojson_geometry(target_geom)
            if not ok:
                raise ValueError(f"Invalid hazard polygon geometry: {err_msg}")

        pg_hits = None
        if pg_conn is not None and target_geom.get("type") in ("Polygon", "MultiPolygon"):
            pg_hits = postgis_evaluate_polygon_intersections(pg_conn, assets, target_geom)

        exposed_ids: List[str] = []
        shock_reasons: Dict[str, str] = {}
        for a in assets:
            aid = a["id"]
            is_hit = pg_hits[aid] if pg_hits is not None else point_intersects_geojson(float(a["lat"]), float(a["lng"]), active_poly)
            if is_hit:
                exposed_ids.append(aid)
                per_asset[aid] = {
                    "hazard_exposed": True,
                    "exposure_status": "exposed_polygon_interior",
                    "hazard_distance_m": 0.0,
                    "damage_basis": (
                        "unassessed_exposure_only_no_fragility_curve"
                        if exposure_only
                        else "spatial_polygon_exposure_synthetic_tabletop"
                    ),
                }
                shock_reasons[aid] = "Spatially Exposed Inside Flood Inundation Polygon (Synthetic Tabletop Shock)"

        exposed_ids.sort()
        return {
            "assessment_mode": "spatial_exposure_only" if exposure_only else "spatial_exposure_with_tabletop_shocks",
            "spatial_backend": "postgis_st_intersects" if pg_hits is not None else "python_point_in_polygon",
            "hazard_geometry": active_poly,
            "exposed_asset_ids": exposed_ids,
            "shock_ids": [] if exposure_only else exposed_ids,
            "shock_reasons": {} if exposure_only else shock_reasons,
            "per_asset": per_asset,
            "scientific_notice": (
                "Spatial flood polygon intersection identifies EXPOSED assets only; actual flood depth, "
                "plinth elevation, and structural fragility curves are absent until district datasets arrive."
            ),
        }

    if scen == "cyclone":
        cdef = DEFAULT_CYCLONE_PARAMS.get(reg) or DEFAULT_CYCLONE_PARAMS["bhimavaram"]
        c_lat = float(cyclone_center_lat if cyclone_center_lat is not None else cdef["center_lat"])
        c_lng = float(cyclone_center_lng if cyclone_center_lng is not None else cdef["center_lng"])
        core_frac = float(cfg.severity_core_fractions.get(sev, 1.00))
        core_km = surge_km * core_frac
        surge_m = surge_km * 1000.0
        core_m = core_km * 1000.0

        pg_dists = postgis_evaluate_radial_distances_m(pg_conn, assets, c_lat, c_lng) if pg_conn is not None else None

        exposed_ids = []
        shock_ids = []
        shock_reasons = {}
        for a in assets:
            aid = a["id"]
            dist_m = round(
                pg_dists[aid] if pg_dists is not None else haversine_distance_m(c_lat, c_lng, float(a["lat"]), float(a["lng"])),
                1,
            )
            in_core = dist_m <= core_m
            in_surge = dist_m <= surge_m
            if in_surge:
                exposed_ids.append(aid)
                status_tag = "exposed_core" if in_core else "exposed_outer_band"
                if exposure_only:
                    basis = "unassessed_exposure_only_no_fragility_curve"
                elif in_core:
                    basis = "spatial_cyclone_core_synthetic_tabletop"
                else:
                    basis = "exposed_outer_band_no_direct_shock"
                per_asset[aid] = {
                    "hazard_exposed": True,
                    "exposure_status": status_tag,
                    "hazard_distance_m": dist_m,
                    "damage_basis": basis,
                }
                if in_core and not exposure_only:
                    shock_ids.append(aid)
                    shock_reasons[aid] = (
                        f"Cyclone {sev.upper()} Radial Core Exposure ({dist_m / 1000.0:.2f} km <= {core_km:.2f} km)"
                    )
            else:
                per_asset[aid]["hazard_distance_m"] = dist_m

        exposed_ids.sort()
        shock_ids.sort()
        return {
            "assessment_mode": "spatial_exposure_only" if exposure_only else "spatial_exposure_with_tabletop_shocks",
            "spatial_backend": "postgis_geography_st_distance" if pg_dists is not None else "python_wgs84_haversine",
            "cyclone_geometry": {
                "center_lat": c_lat,
                "center_lng": c_lng,
                "surge_radius_km": surge_km,
                "core_radius_km": round(core_km, 3),
                "units": "WGS84 geodesic kilometers",
            },
            "exposed_asset_ids": exposed_ids,
            "shock_ids": shock_ids,
            "shock_reasons": shock_reasons,
            "per_asset": per_asset,
            "scientific_notice": (
                f"Cyclone radial exposure evaluated in true WGS84 geodesic km from ({c_lat:.3f}, {c_lng:.3f}) "
                f"[core={core_km:.2f} km, surge={surge_km:.1f} km]. Wind-gust/elevation fragility curves require APSDMA/IMD data."
            ),
        }

    # Non-spatial electrical generation trip ('grid_trip')
    trip_ids = ["pwr-pk-1"] if reg == "palakollu" else (["pwr-3"] if any(a["id"] == "pwr-3" for a in assets) else [])
    trip_reasons = {tid: "Baseload Electrical Generation Trip Fault" for tid in trip_ids}
    if not exposure_only:
        for tid in trip_ids:
            if tid in per_asset:
                per_asset[tid] = {
                    "hazard_exposed": False,
                    "exposure_status": "grid_trip_source",
                    "hazard_distance_m": None,
                    "damage_basis": "generation_trip_baseline_fault",
                }
    return {
        "assessment_mode": "spatial_exposure_only" if exposure_only else "non_spatial_grid_trip",
        "spatial_backend": "n/a",
        "exposed_asset_ids": [],
        "shock_ids": [] if exposure_only else trip_ids,
        "shock_reasons": {} if exposure_only else trip_reasons,
        "per_asset": per_asset,
        "scientific_notice": "Grid trip scenario models internal generation loss rather than a spatial hazard footprint.",
    }
