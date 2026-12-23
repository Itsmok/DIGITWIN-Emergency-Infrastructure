#!/usr/bin/env python3
"""
DIGITWIN: Authorized Andhra Pradesh GIS Agency ETL Conversion & Validation Utility (T3.3 / M2.5)

Prepares agency CSV or GeoJSON files into strictly validated, EPSG:4326 GeoJSON payloads
ready for POST /api/v1/gis/import/geojson, with:
- Unit normalization (backup_minutes -> backup_cap_hours, repair_time_minutes -> repair_time_hrs)
- Missing-coordinate & duplicate-ID validation via validate_geojson_payload()
- Provenance metadata stamping (source_department, dataset_version, provenance_tier)
- Explicit ogr2ogr reprojection guidance for Shapefile (.shp) and GeoPackage (.gpkg) inputs.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.gis_ingestion import validate_geojson_payload


def _parse_num(raw: Any):
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return float(str(raw).strip())
    except ValueError:
        return None


def convert_csv_to_ap_geojson(
    csv_path: Path,
    dataset_name: str,
    source_department: str,
    dataset_version: str,
    layer_type: str,
) -> Dict[str, Any]:
    """Converts an agency CSV file with validated coordinates & normalized engineering units into GeoJSON."""
    features: List[Dict[str, Any]] = []
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for idx, row in enumerate(reader, start=1):
            fid = (row.get("feature_id") or row.get("id") or f"row-{idx}").strip()
            lat = _parse_num(row.get("lat") or row.get("latitude"))
            lng = _parse_num(row.get("lng") or row.get("lon") or row.get("longitude"))
            coords = [lng, lat] if lat is not None and lng is not None else []

            props: Dict[str, Any] = {
                "name": (row.get("name") or "").strip(),
                "sector": (row.get("sector") or "ADMIN").strip().upper(),
                "district": (row.get("district") or "").strip(),
                "mandal": (row.get("mandal") or "").strip(),
                "criticality": int(_parse_num(row.get("criticality")) or 3),
                "capacity": (row.get("capacity") or "").strip(),
            }

            if row.get("backup_cap_hours") is not None and str(row.get("backup_cap_hours")).strip():
                props["backup_cap_hours"] = _parse_num(row.get("backup_cap_hours"))
            elif row.get("backup_minutes") is not None and str(row.get("backup_minutes")).strip():
                bm = _parse_num(row.get("backup_minutes"))
                if bm is not None:
                    props["backup_cap_hours"] = round(bm / 60.0, 2)

            if row.get("repair_time_hrs") is not None and str(row.get("repair_time_hrs")).strip():
                props["repair_time_hrs"] = _parse_num(row.get("repair_time_hrs"))
            elif row.get("repair_time_minutes") is not None and str(row.get("repair_time_minutes")).strip():
                rm = _parse_num(row.get("repair_time_minutes"))
                if rm is not None:
                    props["repair_time_hrs"] = max(1, round(rm / 60.0))

            for opt_col in ("plinth_elevation_m", "flood_failure_depth_m", "wind_design_kmph", "depth_m", "wind_gust_kmph", "depends_on"):
                if row.get(opt_col) not in (None, ""):
                    num = _parse_num(row[opt_col])
                    props[opt_col] = num if (num is not None and opt_col != "depends_on") else str(row[opt_col]).strip()

            features.append({
                "type": "Feature",
                "id": fid,
                "properties": props,
                "geometry": {"type": "Point", "coordinates": coords},
            })

    fc = {
        "type": "FeatureCollection",
        "metadata": {
            "crs": "EPSG:4326",
            "dataset_name": dataset_name,
            "source_department": source_department,
            "dataset_version": dataset_version,
            "layer_type": layer_type,
            "prepared_by": "scripts/prepare_ap_gis.py",
        },
        "features": features,
    }
    return fc


def load_or_reproject_input(
    input_path: Path,
    dataset_name: str,
    source_department: str,
    dataset_version: str,
    layer_type: str,
) -> Dict[str, Any]:
    suffix = input_path.suffix.lower()
    if suffix == ".csv":
        return convert_csv_to_ap_geojson(input_path, dataset_name, source_department, dataset_version, layer_type)
    if suffix in (".geojson", ".json"):
        obj = json.loads(input_path.read_text(encoding="utf-8"))
        if obj.get("type") == "Feature":
            obj = {"type": "FeatureCollection", "features": [obj]}
        return obj
    if suffix in (".shp", ".gpkg"):
        ogr = shutil.which("ogr2ogr")
        if not ogr:
            raise RuntimeError(
                f"Input '{input_path.name}' requires GDAL/ogr2ogr to reproject {suffix} -> EPSG:4326 GeoJSON. "
                f"Run manually: ogr2ogr -f GeoJSON -t_srs EPSG:4326 out.geojson \"{input_path}\""
            )
        tmp_out = input_path.with_suffix(".epsg4326.tmp.geojson")
        try:
            subprocess.check_call([ogr, "-f", "GeoJSON", "-t_srs", "EPSG:4326", str(tmp_out), str(input_path)])
            return json.loads(tmp_out.read_text(encoding="utf-8"))
        finally:
            if tmp_out.exists():
                tmp_out.unlink()
    raise ValueError(f"Unsupported input format '{suffix}'. Supported: .csv, .geojson, .json, .shp, .gpkg")


def main() -> int:
    parser = argparse.ArgumentParser(description="DIGITWIN Andhra Pradesh GIS ETL & Validation Utility")
    parser.add_argument("--input", required=True, help="Input .csv, .geojson, .shp, or .gpkg file path")
    parser.add_argument("--output", required=True, help="Output validated EPSG:4326 GeoJSON path")
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--source-department", required=True)
    parser.add_argument("--dataset-version", default="1.0.0")
    parser.add_argument("--layer-type", required=True)
    parser.add_argument("--crs", default="EPSG:4326")
    args = parser.parse_args()

    fc = load_or_reproject_input(
        Path(args.input),
        args.dataset_name,
        args.source_department,
        args.dataset_version,
        args.layer_type,
    )
    report = validate_geojson_payload(
        geojson_obj=fc,
        dataset_name=args.dataset_name,
        source_department=args.source_department,
        dataset_version=args.dataset_version,
        layer_type=args.layer_type,
        crs=args.crs,
    )
    if not report["is_valid"]:
        print(json.dumps({"status": "VALIDATION_FAILED", "errors": report["errors"], "warnings": report["warnings"]}, indent=2), file=sys.stderr)
        return 1

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_payload = {
        "dataset_name": args.dataset_name,
        "source_department": args.source_department,
        "dataset_version": args.dataset_version,
        "layer_type": args.layer_type,
        "crs": "EPSG:4326",
        "geojson": fc,
        "validation_summary": {
            "valid_feature_count": len(report["valid_features"]),
            "warnings": report["warnings"],
            "provenance": report["provenance"],
        },
    }
    out_path.write_text(json.dumps(out_payload, indent=2), encoding="utf-8")
    print(f"ETL PASSED: {len(report['valid_features'])} features -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
