"""
DIGITWIN: Simulation REST API Router
Endpoints for executing topological cascade simulations, time-stepping,
resetting baseline state, and querying disaster hazard scenarios.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from typing import List, Optional
from app.core.security import (
    enforce_asset_ids_scope,
    enforce_scope_access,
    get_client_ip,
    normalize_scope_token,
    parse_allowed_scopes,
    resolve_principal,
)
from app.database import (
    db_evaluate_spatial_hazard,
    db_get_all_assets,
    db_get_all_edges,
    db_get_all_scenarios,
    db_get_scenario,
    db_log_simulation_run,
    db_write_audit_log,
)
from app.schemas import (
    ScenarioOut,
    SimulationRequest,
    StepRequest,
    SimulationResponse,
    EdgeOut,
    SensitivityRequest,
    SensitivityResponse,
)
from app.core.graph_engine import CascadeSimulationEngine, classify_edge_service
from app.core.sensitivity import PARAMETER_UNCERTAINTY_REGISTER, run_bounded_sensitivity_analysis
from app.core.spatial_hazard import DEFAULT_CYCLONE_PARAMS, DEFAULT_FLOOD_ZONES

router = APIRouter(prefix="/simulation", tags=["Simulation"])


def _execute_simulation(req: SimulationRequest) -> SimulationResponse:
    """Shared execution helper evaluating spatial hazard exposure and cascade propagation."""
    scenario = db_get_scenario(req.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail=f"Scenario '{req.scenario_id}' not found")

    target_region = req.region.lower() if req.region and req.region.lower() != "all" else None
    assets_raw = db_get_all_assets(region=target_region)

    # Include session-scoped custom field incidents matching region BEFORE spatial hazard evaluation
    if req.custom_incidents:
        existing_ids = {a["id"] for a in assets_raw}
        for inc in req.custom_incidents:
            inc_dict = inc.model_dump()
            if inc_dict["id"] not in existing_ids:
                if not target_region or inc_dict.get("region", "").lower() == target_region:
                    assets_raw.append(inc_dict)

    try:
        hazard_exposure = db_evaluate_spatial_hazard(
            scenario_id=req.scenario_id,
            assets=assets_raw,
            region=req.region,
            cyclone_severity=req.cyclone_severity,
            surge_radius_km=req.surge_radius_km,
            hazard_geojson=req.hazard_geojson,
            cyclone_center_lat=req.cyclone_center_lat,
            cyclone_center_lng=req.cyclone_center_lng,
            exposure_only=req.exposure_only,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    initial_disruptions = list(hazard_exposure["shock_ids"])
    if req.scenario_id not in ("flood", "cyclone", "grid_trip", "normal") and req.hazard_geojson is None:
        initial_disruptions = list(scenario["initial_disruptions"])

    if req.manual_fault_id and req.manual_fault_id not in initial_disruptions:
        initial_disruptions.append(req.manual_fault_id)
    if req.manual_fault_ids:
        for m_id in req.manual_fault_ids:
            if m_id not in initial_disruptions:
                initial_disruptions.append(m_id)

    if req.repaired_ids:
        initial_disruptions = [d for d in initial_disruptions if d not in req.repaired_ids]

    edges_raw = db_get_all_edges()
    asset_ids_in_scope = {a["id"] for a in assets_raw}
    scoped_edges = [
        e for e in edges_raw
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope
        and (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    engine = CascadeSimulationEngine(assets_raw, scoped_edges)
    enriched_edges = [
        {
            **e,
            "service_class": classify_edge_service(
                from_sector=next((a.get("sector") for a in assets_raw if a["id"] == (e.get("from_asset_id") or e.get("from"))), None),
                dependency_type=e.get("dependency_type") or e.get("type"),
                explicit_service_class=e.get("service_class"),
            ),
        }
        for e in scoped_edges
    ]
    result = engine.run_simulation(
        initial_disrupted_ids=initial_disruptions,
        time_hour=req.time_hour,
        manual_fault_ids=req.manual_fault_ids,
        repaired_ids=req.repaired_ids,
        hazard_exposure=hazard_exposure,
    )

    return SimulationResponse(
        scenario_name=scenario["name"],
        region=(req.region or "bhimavaram").lower(),
        sim_time_hour=req.time_hour,
        resilience_score=result["resilience_score"],
        operational_count=result["operational_count"],
        at_risk_count=result["at_risk_count"],
        disrupted_count=result["disrupted_count"],
        compute_time_ms=result["compute_time_ms"],
        iterations=result["iterations"],
        converged=result["converged"],
        assessment_mode=hazard_exposure.get("assessment_mode"),
        spatial_backend=hazard_exposure.get("spatial_backend"),
        exposed_count=len(hazard_exposure.get("exposed_asset_ids") or []),
        exposed_asset_ids=hazard_exposure.get("exposed_asset_ids") or [],
        scientific_notice=hazard_exposure.get("scientific_notice"),
        assets=result["assets"],
        edges=enriched_edges,
    )


@router.get("/hazard-zones")
def list_canonical_hazard_zones(principal: dict = Depends(resolve_principal)):
    """Returns canonical EPSG:4326 synthetic flood polygons and cyclone center parameters shared with UI."""
    return {
        "crs": "EPSG:4326",
        "flood_zones": DEFAULT_FLOOD_ZONES,
        "cyclone_params": DEFAULT_CYCLONE_PARAMS,
    }


@router.get("/scenarios", response_model=List[ScenarioOut])
def list_scenarios(principal: dict = Depends(resolve_principal)):
    """Returns pre-configured disaster hazard scenarios."""
    return db_get_all_scenarios()


@router.get("/edges", response_model=List[EdgeOut])
def list_dependency_edges(
    request: Request,
    region: Optional[str] = Query(None, description="Optional region scope filter"),
    principal: dict = Depends(resolve_principal),
):
    """Returns multi-sector infrastructure dependency edges within caller's authorized scope."""
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if region is not None:
        enforce_scope_access(principal, target_region=region, request=request, resource_id=region)

    edges = db_get_all_edges()
    if region or allowed is not None:
        assets = db_get_all_assets(region=region)
        if allowed is not None:
            assets = [a for a in assets if normalize_scope_token(a.get("region")) in allowed]
        scoped_ids = {a["id"] for a in assets}
        edges = [
            e for e in edges
            if (e.get("from_asset_id") or e.get("from")) in scoped_ids
            and (e.get("to_asset_id") or e.get("to")) in scoped_ids
        ]
    return edges


@router.get("/validate-topology")
def validate_topology(
    request: Request,
    region: Optional[str] = Query("bhimavaram", description="Region to validate graph integrity for"),
    principal: dict = Depends(resolve_principal),
):
    """Validates graph properties, coordinate bounds, and region isolation within caller's authorized scope."""
    enforce_scope_access(principal, target_region=region, request=request, resource_id=str(region or ""))
    target_region = region.lower() if region and region.lower() != "all" else None
    assets_raw = db_get_all_assets(region=target_region)
    edges_raw = db_get_all_edges()
    asset_ids = {a["id"] for a in assets_raw}
    scoped_edges = [
        e for e in edges_raw
        if (e.get("from_asset_id") or e.get("from")) in asset_ids
        and (e.get("to_asset_id") or e.get("to")) in asset_ids
    ]
    engine = CascadeSimulationEngine(assets_raw, scoped_edges)
    report = engine.validate_graph_integrity()
    report["region"] = (region or "bhimavaram").lower()
    return report


@router.post("/run", response_model=SimulationResponse)
def run_simulation(
    req: SimulationRequest,
    request: Request,
    principal: dict = Depends(resolve_principal),
):
    """
    Executes multi-sector cascade propagation using NetworkX.
    Enforces server-side district/region isolation against caller credentials.
    """
    enforce_scope_access(principal, target_region=req.region, request=request, resource_id=str(req.region))
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if allowed is not None:
        all_region_map = {a["id"]: a.get("region", "") for a in db_get_all_assets()}
        ref_ids = list(req.manual_fault_ids or []) + list(req.repaired_ids or [])
        if req.manual_fault_id:
            ref_ids.append(req.manual_fault_id)
        enforce_asset_ids_scope(principal, ref_ids, all_region_map, request=request)
        for inc in (req.custom_incidents or []):
            enforce_scope_access(principal, target_region=inc.region, request=request, resource_id=inc.id)

    res = _execute_simulation(req)
    db_log_simulation_run(
        scenario_id=req.scenario_id,
        time_hour=req.time_hour,
        resilience_score=res.resilience_score,
        operational_count=res.operational_count,
        at_risk_count=res.at_risk_count,
        disrupted_count=res.disrupted_count,
        compute_time_ms=res.compute_time_ms,
        region=(req.region or "bhimavaram").lower(),
    )
    action_name = "INCIDENT_CREATE" if req.custom_incidents else "SIMULATION_RUN"
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action=action_name,
        resource_type="simulation",
        resource_id=f"{req.region}:{req.scenario_id}",
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"T+{req.time_hour}h resilience={res.resilience_score}% disrupted={res.disrupted_count}",
    )
    return res


@router.post("/step", response_model=SimulationResponse)
def step_simulation(
    req: StepRequest,
    request: Request,
    principal: dict = Depends(resolve_principal),
):
    """Advances the simulation clock by delta_hours (clamped at 24h) and recalculates cascades."""
    enforce_scope_access(principal, target_region=req.region, request=request, resource_id=str(req.region))
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if allowed is not None:
        all_region_map = {a["id"]: a.get("region", "") for a in db_get_all_assets()}
        ref_ids = list(req.manual_fault_ids or []) + list(req.repaired_ids or [])
        if req.manual_fault_id:
            ref_ids.append(req.manual_fault_id)
        enforce_asset_ids_scope(principal, ref_ids, all_region_map, request=request)
        for inc in (req.custom_incidents or []):
            enforce_scope_access(principal, target_region=inc.region, request=request, resource_id=inc.id)

    next_hour = min(24, req.time_hour + req.delta_hours)
    stepped_req = req.model_copy(update={"time_hour": next_hour})
    res = _execute_simulation(stepped_req)
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="SIMULATION_STEP",
        resource_type="simulation",
        resource_id=f"{req.region}:{req.scenario_id}",
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"Stepped to T+{next_hour}h resilience={res.resilience_score}%",
    )
    return res


@router.post("/reset", response_model=SimulationResponse)
def reset_simulation(
    request: Request,
    region: Optional[str] = Query("bhimavaram", description="Region to reset to nominal baseline"),
    principal: dict = Depends(resolve_principal),
):
    """Restores the selected region to the 100% nominal baseline state at T+0h."""
    enforce_scope_access(principal, target_region=region, request=request, resource_id=str(region or ""))
    res = _execute_simulation(SimulationRequest(scenario_id="normal", region=region, time_hour=0))
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="SIMULATION_RESET",
        resource_type="simulation",
        resource_id=str(region or "bhimavaram"),
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details="Baseline restored at T+0h",
    )
    return res


@router.get("/uncertainty-register")
def get_uncertainty_register(principal: dict = Depends(resolve_principal)):
    """Returns M2.4 parameter uncertainty register classifying synthetic vs external vs unknown parameters."""
    return {
        "parameters": list(PARAMETER_UNCERTAINTY_REGISTER.values()),
        "scientific_notice": (
            "Synthetic exploratory sensitivity bounds only; unknown physical fragility curves "
            "require external APSDMA/IMD/CWC/R&B calibration."
        ),
    }


@router.post("/sensitivity", response_model=SensitivityResponse)
def run_sensitivity_analysis(
    req: SensitivityRequest,
    request: Request,
    principal: dict = Depends(resolve_principal),
):
    """
    Runs deterministic bounded parameter sensitivity & optional seeded multi-parameter exploration (M2.4).
    Enforces strict server-side district isolation and input validation.
    """
    enforce_scope_access(principal, target_region=req.region, request=request, resource_id=str(req.region))
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if allowed is not None:
        all_region_map = {a["id"]: a.get("region", "") for a in db_get_all_assets()}
        ref_ids = list(req.manual_fault_ids or []) + list(req.repaired_ids or [])
        enforce_asset_ids_scope(principal, ref_ids, all_region_map, request=request)
        for inc in (req.custom_incidents or []):
            enforce_scope_access(principal, target_region=inc.region, request=request, resource_id=inc.id)

    scenario = db_get_scenario(req.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail=f"Scenario '{req.scenario_id}' not found")

    target_region = req.region.lower() if req.region and req.region.lower() != "all" else None
    assets_raw = db_get_all_assets(region=target_region)
    if req.custom_incidents:
        existing_ids = {a["id"] for a in assets_raw}
        for inc in req.custom_incidents:
            inc_dict = inc.model_dump()
            if inc_dict["id"] not in existing_ids:
                if not target_region or inc_dict.get("region", "").lower() == target_region:
                    assets_raw.append(inc_dict)

    edges_raw = db_get_all_edges()
    asset_ids_in_scope = {a["id"] for a in assets_raw}
    scoped_edges = [
        e for e in edges_raw
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope
        and (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    p_bounds = (
        {k: {"lower_pct": v.lower_pct, "upper_pct": v.upper_pct} for k, v in req.parameter_bounds.items()}
        if req.parameter_bounds
        else None
    )
    res_dict = req.resources.model_dump() if req.resources else None

    try:
        out = run_bounded_sensitivity_analysis(
            assets=assets_raw,
            edges=scoped_edges,
            scenario_id=req.scenario_id,
            region=(req.region or "bhimavaram").lower(),
            time_hour=req.time_hour,
            cyclone_severity=req.cyclone_severity or "cat4",
            surge_radius_km=req.surge_radius_km if req.surge_radius_km is not None else 12.0,
            resources=res_dict,
            strategy=req.strategy,
            selected_parameters=req.selected_parameters,
            lower_pct=req.lower_pct,
            upper_pct=req.upper_pct,
            parameter_bounds=p_bounds,
            steps_per_parameter=req.steps_per_parameter,
            ensemble_samples=req.ensemble_samples,
            random_seed=req.random_seed,
            hazard_geojson=req.hazard_geojson,
            cyclone_center_lat=req.cyclone_center_lat,
            cyclone_center_lng=req.cyclone_center_lng,
            manual_fault_ids=req.manual_fault_ids,
            repaired_ids=req.repaired_ids,
            exposure_only=req.exposure_only,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="SENSITIVITY_ANALYSIS",
        resource_type="simulation",
        resource_id=f"{req.region}:{req.scenario_id}",
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=(
            f"scenarios={out['total_scenarios_evaluated']} "
            f"res_span=[{out['envelope']['min_resilience_pct']}%..{out['envelope']['max_resilience_pct']}%]"
        ),
    )
    return SensitivityResponse(**out)
