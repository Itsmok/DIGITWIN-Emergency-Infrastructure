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
from app.core.gis_workspace import evaluate_physical_fragility_if_supplied
from app.core.graph_engine import CascadeSimulationEngine
from app.core.security import (
    enforce_scope_access,
    get_client_ip,
    normalize_scope_token,
    parse_allowed_scopes,
    require_roles,
    resolve_principal,
)
from app.database import (
    db_evaluate_spatial_hazard,
    db_get_gis_dataset,
    db_get_imported_features,
    db_list_gis_datasets,
    db_load_gis_workspace,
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


class WorkspaceSimulationRequest(BaseModel):
    hazard_dataset_id: Optional[str] = Field(default=None, description="Optional separate imported hazard polygon dataset ID")
    scenario_id: str = Field(default="flood", description="Scenario mode: flood or cyclone")
    time_hour: int = Field(default=0, ge=0, le=24)
    cyclone_severity: str = Field(default="cat4")
    surge_radius_km: float = Field(default=12.0, ge=0.5, le=100.0)
    hazard_wind_kmph: Optional[float] = Field(default=None, ge=0.0, le=350.0)
    auto_infer_proximity_edges: bool = Field(default=False, description="Opt-in proximity edge inference (explicitly tagged heuristic)")
    link_radius_km: float = Field(default=5.0, ge=0.1, le=50.0)
    exposure_only: bool = False


@router.post("/datasets/{dataset_id}/simulate")
def simulate_imported_gis_workspace(
    dataset_id: str,
    req: WorkspaceSimulationRequest,
    request: Request,
    principal: dict = Depends(resolve_principal),
):
    """Activates imported GIS dataset(s) as an isolated digital twin simulation workspace (M2.5 / T3.2)."""
    ds = db_get_gis_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail=f"GIS dataset '{dataset_id}' not found")

    ds_ids = [dataset_id]
    if req.hazard_dataset_id and req.hazard_dataset_id != dataset_id:
        hds = db_get_gis_dataset(req.hazard_dataset_id)
        if not hds:
            raise HTTPException(status_code=404, detail=f"Hazard GIS dataset '{req.hazard_dataset_id}' not found")
        ds_ids.append(req.hazard_dataset_id)

    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if allowed is not None:
        for check_ds_id in ds_ids:
            check_ds = db_get_gis_dataset(check_ds_id)
            dists = (check_ds or {}).get("provenance", {}).get("districts") or []
            if not dists or any(normalize_scope_token(d) not in allowed for d in dists):
                enforce_scope_access(
                    principal,
                    target_district=(dists[0] if dists else "unspecified"),
                    request=request,
                    resource_id=check_ds_id,
                )

    ws = db_load_gis_workspace(
        dataset_ids=ds_ids,
        auto_infer_proximity_edges=req.auto_infer_proximity_edges,
        link_radius_km=req.link_radius_km,
    )
    if not ws["assets"]:
        raise HTTPException(
            status_code=422,
            detail="Selected GIS dataset contains zero infrastructure nodes in sectors PWR/WTR/MED/TEL/TRN.",
        )

    region_tok = ws["assets"][0].get("region", "pilot_gis")
    try:
        hazard_exp = db_evaluate_spatial_hazard(
            scenario_id=req.scenario_id,
            assets=ws["assets"],
            region=region_tok,
            cyclone_severity=req.cyclone_severity,
            surge_radius_km=req.surge_radius_km,
            hazard_geojson=ws["hazard_geojson"],
            exposure_only=req.exposure_only,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    shocks = list(hazard_exp["shock_ids"])
    fragility = evaluate_physical_fragility_if_supplied(
        ws["assets"],
        ws["hazard_features"],
        hazard_exp.get("exposed_asset_ids") or [],
        hazard_wind_kmph=req.hazard_wind_kmph,
    )
    if not req.exposure_only:
        for sid in fragility["calibrated_shock_ids"]:
            if sid not in shocks:
                shocks.append(sid)
        if fragility["calibrated_surviving_ids"]:
            surv = set(fragility["calibrated_surviving_ids"])
            shocks = [s for s in shocks if s not in surv]

    engine = CascadeSimulationEngine(ws["assets"], ws["edges"])
    sim_out = engine.run_simulation(
        initial_disrupted_ids=shocks,
        time_hour=req.time_hour,
        hazard_exposure=hazard_exp,
    )

    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="GIS_WORKSPACE_SIMULATE",
        resource_type="gis_dataset",
        resource_id=dataset_id,
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"assets={len(ws['assets'])} explicit_edges={ws['explicit_edge_count']} prox_edges={ws['proximity_edge_count']} res={sim_out['resilience_score']}%",
    )

    return {
        "dataset_id": dataset_id,
        "region": region_tok,
        "scenario_id": req.scenario_id,
        "sim_time_hour": req.time_hour,
        "resilience_score": sim_out["resilience_score"],
        "operational_count": sim_out["operational_count"],
        "at_risk_count": sim_out["at_risk_count"],
        "disrupted_count": sim_out["disrupted_count"],
        "assessment_mode": hazard_exp.get("assessment_mode"),
        "spatial_backend": hazard_exp.get("spatial_backend"),
        "exposed_asset_ids": hazard_exp.get("exposed_asset_ids") or [],
        "physical_fragility_evaluation": fragility,
        "explicit_edge_count": ws["explicit_edge_count"],
        "proximity_edge_count": ws["proximity_edge_count"],
        "workspace_provenance": ws["provenance_records"],
        "calibration_gaps": ws["calibration_gaps"],
        "assets": sim_out["assets"],
        "edges": ws["edges"],
    }
