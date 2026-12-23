"""
DIGITWIN: Recovery Optimization REST API Router
Endpoints for Mixed-Integer Programming (MIP) / Heuristic recovery dispatch
and multi-strategy comparative decision-support.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from app.core.security import (
    enforce_asset_ids_scope,
    enforce_scope_access,
    get_client_ip,
    parse_allowed_scopes,
    resolve_principal,
)
from app.database import db_evaluate_spatial_hazard, db_get_all_assets, db_get_all_edges, db_get_scenario, db_write_audit_log
from app.schemas import OptimizationResponse
from app.core.counterfactuals import compute_counterfactual_bottlenecks
from app.core.graph_engine import CascadeSimulationEngine
from app.core.optimizer import RecoveryOptimizer, VALID_STRATEGIES

router = APIRouter(prefix="/optimizer", tags=["Optimizer"])


def _build_optimizer_for_query(
    scenario_id: str,
    region: str,
    time_hour: int,
    cyclone_severity: str,
    surge_radius_km: float,
    fault_ids: Optional[str],
    repaired_ids: Optional[str],
) -> RecoveryOptimizer:
    scenario = db_get_scenario(scenario_id)
    target_region = region.lower() if region and region.lower() != "all" else None
    assets_raw = db_get_all_assets(region=target_region)
    hazard_exposure = db_evaluate_spatial_hazard(
        scenario_id=scenario_id,
        assets=assets_raw,
        region=region,
        cyclone_severity=cyclone_severity,
        surge_radius_km=surge_radius_km,
    )
    disruptions = list(hazard_exposure["shock_ids"])
    if scenario_id not in ("flood", "cyclone", "grid_trip", "normal") and scenario:
        disruptions = list(scenario["initial_disruptions"])

    manual_fault_list = [f.strip() for f in fault_ids.split(",") if f.strip()] if fault_ids else []
    rep_list = [r.strip() for r in repaired_ids.split(",") if r.strip()] if repaired_ids else []

    edges_raw = db_get_all_edges()

    asset_ids_in_scope = {a["id"] for a in assets_raw}
    scoped_edges = [
        e for e in edges_raw
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope
        and (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    engine = CascadeSimulationEngine(assets_raw, scoped_edges)
    sim_ctx = {
        "initial_disrupted_ids": list(disruptions),
        "time_hour": time_hour,
        "manual_fault_ids": list(manual_fault_list),
        "repaired_ids": list(rep_list),
        "hazard_exposure": hazard_exposure,
    }
    sim_result = engine.run_simulation(
        initial_disrupted_ids=disruptions,
        time_hour=time_hour,
        manual_fault_ids=manual_fault_list,
        repaired_ids=rep_list,
        hazard_exposure=hazard_exposure,
    )
    return RecoveryOptimizer(sim_result["assets"], engine, simulation_context=sim_ctx)


@router.post("/solve", response_model=OptimizationResponse)
def solve_recovery_plan(
    request: Request,
    scenario_id: str = Query("flood", description="Active disaster scenario"),
    region: str = Query("bhimavaram", description="Geographical district/region"),
    strategy: str = Query("bottleneck_cascade", description="Optimization strategy: bottleneck_cascade, life_safety, rapid_feasibility, balanced"),
    time_hour: int = Query(0, ge=0, le=24, description="Simulation time tick (hours)"),
    cyclone_severity: str = Query("cat4", description="Cyclone intensity when scenario_id=cyclone"),
    surge_radius_km: float = Query(12.0, ge=0.0, le=100.0, description="Storm surge radius (km)"),
    teams: int = Query(6, ge=0, description="Available emergency repair teams"),
    techs: int = Query(12, ge=0, description="Available specialist technicians"),
    vehicles: int = Query(8, ge=0, description="Available utility/emergency vehicles"),
    heavy: int = Query(3, ge=0, description="Available heavy engineering units (cranes/dozers)"),
    pumps: int = Query(4, ge=0, description="Available dewatering pump trailers"),
    generators: int = Query(4, ge=0, description="Available mobile trailer generators"),
    max_shift_hours: int = Query(24, ge=1, le=72, description="Operational recovery window in hours"),
    fault_ids: Optional[str] = Query(None, description="Comma-separated manual fault asset IDs"),
    repaired_ids: Optional[str] = Query(None, description="Comma-separated repaired asset IDs"),
    principal: dict = Depends(resolve_principal),
):
    """
    Computes an optimal recovery action queue using Google OR-Tools MIP solver
    (or transparent heuristic fallback) under multi-resource and shift constraints.
    """
    if strategy not in VALID_STRATEGIES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid optimization strategy '{strategy}'. Supported: {', '.join(sorted(VALID_STRATEGIES))}",
        )
    enforce_scope_access(principal, target_region=region, request=request, resource_id=region)
    if parse_allowed_scopes(principal.get("district_scope", "all")) is not None:
        ref_ids = [x.strip() for x in ((fault_ids or "") + "," + (repaired_ids or "")).split(",") if x.strip()]
        if ref_ids:
            region_map = {a["id"]: a.get("region", "") for a in db_get_all_assets()}
            enforce_asset_ids_scope(principal, ref_ids, region_map, request=request)
    optimizer = _build_optimizer_for_query(
        scenario_id, region, time_hour, cyclone_severity, surge_radius_km, fault_ids, repaired_ids
    )
    resources_dict = {
        "teams": teams,
        "techs": techs,
        "vehicles": vehicles,
        "heavy": heavy,
        "pumps": pumps,
        "generators": generators,
        "max_shift_hours": max_shift_hours,
    }
    plan = optimizer.solve_recovery_plan(resources=resources_dict, strategy=strategy)
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="OPTIMIZER_SOLVE",
        resource_type="optimizer",
        resource_id=f"{region}:{scenario_id}:{strategy}",
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"feasible={plan['feasible_actions_count']} blocked={plan['blocked_actions_count']} solver={plan['solver_engine'][:40]}",
    )
    return plan


@router.post("/compare")
def compare_recovery_strategies(
    request: Request,
    scenario_id: str = Query("flood"),
    region: str = Query("bhimavaram"),
    time_hour: int = Query(0, ge=0, le=24),
    cyclone_severity: str = Query("cat4"),
    surge_radius_km: float = Query(12.0, ge=0.0, le=100.0),
    teams: int = Query(6, ge=0),
    techs: int = Query(12, ge=0),
    vehicles: int = Query(8, ge=0),
    heavy: int = Query(3, ge=0),
    pumps: int = Query(4, ge=0),
    generators: int = Query(4, ge=0),
    max_shift_hours: int = Query(24, ge=1, le=72),
    fault_ids: Optional[str] = Query(None),
    repaired_ids: Optional[str] = Query(None),
    principal: dict = Depends(resolve_principal),
):
    """Compares expected restoration metrics across all 4 recovery strategies."""
    enforce_scope_access(principal, target_region=region, request=request, resource_id=region)
    if parse_allowed_scopes(principal.get("district_scope", "all")) is not None:
        ref_ids = [x.strip() for x in ((fault_ids or "") + "," + (repaired_ids or "")).split(",") if x.strip()]
        if ref_ids:
            region_map = {a["id"]: a.get("region", "") for a in db_get_all_assets()}
            enforce_asset_ids_scope(principal, ref_ids, region_map, request=request)
    optimizer = _build_optimizer_for_query(
        scenario_id, region, time_hour, cyclone_severity, surge_radius_km, fault_ids, repaired_ids
    )
    plan = optimizer.solve_recovery_plan(
        resources={
            "teams": teams,
            "techs": techs,
            "vehicles": vehicles,
            "heavy": heavy,
            "pumps": pumps,
            "generators": generators,
            "max_shift_hours": max_shift_hours,
        },
        strategy="bottleneck_cascade",
    )
    return {
        "solver_engine": plan["solver_engine"],
        "strategy_comparisons": plan["strategy_comparisons"],
    }


@router.post("/counterfactuals")
def analyze_counterfactual_bottlenecks(
    request: Request,
    scenario_id: str = Query("flood"),
    region: str = Query("bhimavaram"),
    strategy: str = Query("bottleneck_cascade"),
    time_hour: int = Query(0, ge=0, le=24),
    cyclone_severity: str = Query("cat4"),
    surge_radius_km: float = Query(12.0, ge=0.0, le=100.0),
    teams: int = Query(6, ge=0),
    techs: int = Query(12, ge=0),
    vehicles: int = Query(8, ge=0),
    heavy: int = Query(3, ge=0),
    pumps: int = Query(4, ge=0),
    generators: int = Query(4, ge=0),
    max_shift_hours: int = Query(24, ge=1, le=72),
    fault_ids: Optional[str] = Query(None),
    repaired_ids: Optional[str] = Query(None),
    principal: dict = Depends(resolve_principal),
):
    """Computes explainable leave-one-out node fragility & +1 marginal resource counterfactuals (T4.1)."""
    if strategy not in VALID_STRATEGIES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid optimization strategy '{strategy}'. Supported: {', '.join(sorted(VALID_STRATEGIES))}",
        )
    enforce_scope_access(principal, target_region=region, request=request, resource_id=region)
    if parse_allowed_scopes(principal.get("district_scope", "all")) is not None:
        ref_ids = [x.strip() for x in ((fault_ids or "") + "," + (repaired_ids or "")).split(",") if x.strip()]
        if ref_ids:
            region_map = {a["id"]: a.get("region", "") for a in db_get_all_assets()}
            enforce_asset_ids_scope(principal, ref_ids, region_map, request=request)

    scenario = db_get_scenario(scenario_id)
    target_region = region.lower() if region and region.lower() != "all" else None
    assets_raw = db_get_all_assets(region=target_region)
    hazard_exposure = db_evaluate_spatial_hazard(
        scenario_id=scenario_id,
        assets=assets_raw,
        region=region,
        cyclone_severity=cyclone_severity,
        surge_radius_km=surge_radius_km,
    )
    disruptions = list(hazard_exposure["shock_ids"])
    if scenario_id not in ("flood", "cyclone", "grid_trip", "normal") and scenario:
        disruptions = list(scenario["initial_disruptions"])

    manual_fault_list = [f.strip() for f in fault_ids.split(",") if f.strip()] if fault_ids else []
    rep_list = [r.strip() for r in repaired_ids.split(",") if r.strip()] if repaired_ids else []
    edges_raw = db_get_all_edges()
    asset_ids_in_scope = {a["id"] for a in assets_raw}
    scoped_edges = [
        e for e in edges_raw
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope
        and (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    result = compute_counterfactual_bottlenecks(
        assets=assets_raw,
        edges=scoped_edges,
        initial_disrupted_ids=disruptions,
        time_hour=time_hour,
        manual_fault_ids=manual_fault_list,
        repaired_ids=rep_list,
        hazard_exposure=hazard_exposure,
        resources={
            "teams": teams,
            "techs": techs,
            "vehicles": vehicles,
            "heavy": heavy,
            "pumps": pumps,
            "generators": generators,
            "max_shift_hours": max_shift_hours,
        },
        strategy=strategy,
    )
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="COUNTERFACTUAL_ANALYSIS",
        resource_type="optimizer",
        resource_id=f"{region}:{scenario_id}:{strategy}",
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"base_res={result['baseline_resilience_pct']}% bottlenecks={len(result['top_node_bottlenecks'])}",
    )
    return result
