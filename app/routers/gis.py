"""
DIGITWIN: Andhra Pradesh GIS Data Ingestion & Integration Router
Supports validated ingestion of authorized departmental GeoJSON and CSV datasets,
CRS verification, provenance registration, and sample APSDMA templates.
"""

from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field

from app.core.gis_ingestion import (
    MAX_CSV_BYTES,
    SUPPORTED_LAYER_TYPES,
    csv_to_geojson_collection,
    validate_geojson_payload,
)
from app.core.security import (
    enforce_scope_access,
    get_client_ip,
    normalize_scope_token,
    parse_allowed_scopes,
    require_roles,
    resolve_principal,
)
from app.database import (
    db_get_imported_features,
    db_list_gis_datasets,
    db_save_gis_dataset,
    db_write_audit_log,
)

router = APIRouter(prefix="/gis", tags=["Andhra Pradesh GIS Ingestion"])


class GeoJSONImportRequest(BaseModel):
    dataset_name: str = Field(..., min_length=2, max_length=120)
    source_department: str = Field(..., min_length=2, max_length=120)
    dataset_version: str = Field(default="1.0.0", max_length=32)
    layer_type: str = Field(..., description="Supported AP GIS layer category")
    crs: str = Field(default="EPSG:4326")
    geojson: Dict[str, Any]


class CSVImportRequest(BaseModel):
    dataset_name: str = Field(..., min_length=2, max_length=120)
    source_department: str = Field(..., min_length=2, max_length=120)
    dataset_version: str = Field(default="1.0.0", max_length=32)
    layer_type: str = Field(..., description="Supported AP GIS layer category")
    crs: str = Field(default="EPSG:4326")
    csv_content: str = Field(..., min_length=10, max_length=MAX_CSV_BYTES)


@router.get("/layers")
def get_supported_layers(principal: dict = Depends(resolve_principal)):
    """Lists all supported APSDMA geospatial layer schemas and formats."""
    return {
        "supported_layers": list(SUPPORTED_LAYER_TYPES),
        "supported_import_formats": ["GeoJSON (FeatureCollection, EPSG:4326)", "CSV (validated lat/lng WGS84)"],
        "planned_pilot_formats": ["GeoPackage (.gpkg via GDAL/Fiona)", "Shapefile (.shp/.dbf/.prj)", "GeoTIFF flood depth rasters"],
        "target_crs": "EPSG:4326",
    }


def _enforce_gis_features_scope(principal: dict, valid_features: list, request: Request, resource_name: str) -> None:
    """Blocks cross-district GIS validation or imports for jurisdiction-scoped callers."""
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if allowed is None:
        return
    for feat in valid_features:
        dist = feat.get("district", "")
        mandal = feat.get("mandal", "")
        if normalize_scope_token(dist) in allowed or normalize_scope_token(mandal) in allowed:
            continue
        enforce_scope_access(
            principal,
            target_district=dist or mandal or "unspecified",
            request=request,
            resource_id=resource_name,
        )


@router.post("/validate")
def validate_gis_dataset(
    req: GeoJSONImportRequest,
    request: Request,
    principal: dict = Depends(resolve_principal),
):
    """Dry-run validation of a GeoJSON FeatureCollection without persisting data."""
    report = validate_geojson_payload(
        geojson_obj=req.geojson,
        dataset_name=req.dataset_name,
        source_department=req.source_department,
        dataset_version=req.dataset_version,
        layer_type=req.layer_type,
        crs=req.crs,
    )
    if report["valid_features"]:
        _enforce_gis_features_scope(principal, report["valid_features"], request, req.dataset_name)
    return {
        "is_valid": report["is_valid"],
        "crs": report["crs"],
        "valid_feature_count": len(report["valid_features"]),
        "rejected_count": report["rejected_count"],
        "errors": report["errors"],
        "warnings": report["warnings"],
        "provenance": report.get("provenance", {}),
    }


@router.post("/import/geojson", status_code=status.HTTP_201_CREATED)
def import_geojson_dataset(
    req: GeoJSONImportRequest,
    request: Request,
    principal: dict = Depends(require_roles("apsdma_admin", "system_admin", "district_operator")),
):
    """Validates and registers an authorized GeoJSON dataset with provenance metadata."""
    report = validate_geojson_payload(
        geojson_obj=req.geojson,
        dataset_name=req.dataset_name,
        source_department=req.source_department,
        dataset_version=req.dataset_version,
        layer_type=req.layer_type,
        crs=req.crs,
    )
    if not report["is_valid"]:
        db_write_audit_log(
            actor_username=principal["username"],
            actor_role=principal["role"],
            action="GIS_IMPORT",
            resource_type="gis_dataset",
            resource_id=req.dataset_name,
            outcome="REJECTED",
            client_ip=get_client_ip(request),
            details="; ".join(report["errors"][:3]),
        )
        raise HTTPException(
            status_code=422,
            detail={
                "message": "GIS GeoJSON dataset validation failed.",
                "errors": report["errors"],
                "warnings": report["warnings"],
            },
        )

    if report["valid_features"]:
        _enforce_gis_features_scope(principal, report["valid_features"], request, req.dataset_name)

    saved = db_save_gis_dataset(
        dataset_id=report["suggested_dataset_id"],
        dataset_name=req.dataset_name,
        source_department=req.source_department,
        dataset_version=req.dataset_version,
        layer_type=req.layer_type,
        crs=report["crs"],
        validation_status="VALIDATED",
        provenance=report["provenance"],
        created_by=principal["username"],
        features=report["valid_features"],
    )
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="GIS_IMPORT",
        resource_type="gis_dataset",
        resource_id=saved["id"],
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"Imported {saved['feature_count']} GeoJSON features ({req.layer_type}) from {req.source_department}",
    )
    return {
        "dataset": saved,
        "warnings": report["warnings"],
    }


@router.post("/import/csv", status_code=status.HTTP_201_CREATED)
def import_csv_dataset(
    req: CSVImportRequest,
    request: Request,
    principal: dict = Depends(require_roles("apsdma_admin", "system_admin", "district_operator")),
):
    """Converts validated tabular CSV coordinate data into GeoJSON features and registers them."""
    geojson_obj = csv_to_geojson_collection(req.csv_content)
    geo_req = GeoJSONImportRequest(
        dataset_name=req.dataset_name,
        source_department=req.source_department,
        dataset_version=req.dataset_version,
        layer_type=req.layer_type,
        crs=req.crs,
        geojson=geojson_obj,
    )
    return import_geojson_dataset(geo_req, request, principal)


@router.get("/datasets")
def list_gis_datasets(principal: dict = Depends(resolve_principal)):
    """Lists registered GIS datasets filtered strictly to caller's authorized district_scope."""
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    datasets = db_list_gis_datasets()
    if allowed is None:
        return datasets
    filtered = []
    for ds in datasets:
        dists = ds.get("provenance", {}).get("districts") or []
        if dists and all(normalize_scope_token(d) in allowed for d in dists):
            filtered.append(ds)
    return filtered


@router.get("/features")
def list_imported_gis_features(
    request: Request,
    dataset_id: Optional[str] = Query(None),
    layer_type: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    principal: dict = Depends(resolve_principal),
):
    """Queries validated imported spatial features strictly within caller's district_scope."""
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if district is not None:
        enforce_scope_access(principal, target_district=district, request=request, resource_id=district)

    if allowed is not None and dataset_id:
        for ds in db_list_gis_datasets():
            if ds["id"] == dataset_id:
                dists = ds.get("provenance", {}).get("districts") or []
                if not dists or any(normalize_scope_token(d) not in allowed for d in dists):
                    enforce_scope_access(
                        principal,
                        target_district=(dists[0] if dists else "unspecified"),
                        request=request,
                        resource_id=dataset_id,
                    )

    features = db_get_imported_features(dataset_id=dataset_id, layer_type=layer_type, district=district)
    if allowed is not None:
        features = [
            f for f in features
            if normalize_scope_token(f.get("district")) in allowed
            or normalize_scope_token(f.get("mandal")) in allowed
        ]
    return features


@router.get("/template/geojson")
def get_sample_geojson_template(principal: dict = Depends(resolve_principal)):
    """Returns a strictly labeled synthetic sample GeoJSON template demonstrating APSDMA ingestion formatting."""
    return {
        "type": "FeatureCollection",
        "metadata": {
            "crs": "EPSG:4326",
            "notice": "SYNTHETIC TEMPLATE ONLY - NOT OFFICIAL GOVERNMENT DATA",
        },
        "features": [
            {
                "type": "Feature",
                "id": "tpl-sub-001",
                "properties": {
                    "name": "[TEMPLATE] District 132kV Receiving Station",
                    "sector": "PWR",
                    "district": "West Godavari",
                    "mandal": "Bhimavaram",
                    "criticality": 5,
                    "capacity": "132/33 kV",
                },
                "geometry": {"type": "Point", "coordinates": [81.5225, 16.5445]},
            }
        ],
    }


@router.get("/template/csv")
def get_sample_csv_template(principal: dict = Depends(resolve_principal)):
    """Returns a strictly labeled synthetic CSV import template."""
    csv_body = (
        "feature_id,name,sector,lat,lng,district,mandal,criticality,capacity\n"
        "tpl-med-001,[TEMPLATE] Cyclone Relief Medical Post,MED,16.5290,81.7320,West Godavari,Palakollu,4,150 Beds\n"
    )
    return Response(content=csv_body, media_type="text/csv")
