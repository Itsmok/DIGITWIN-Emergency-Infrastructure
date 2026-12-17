"""
DIGITWIN: Simulation REST API Router
Endpoints for executing topological cascade simulations, time-stepping,
resetting baseline state, and querying disaster hazard scenarios.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from app.database import db_get_all_assets, db_get_all_edges, db_get_all_scenarios, db_get_scenario
from app.schemas import ScenarioOut, SimulationRequest, StepRequest, SimulationResponse, EdgeOut
from app.core.graph_engine import CascadeSimulationEngine, resolve_scenario_disruptions

router = APIRouter(prefix="/simulation", tags=["Simulation"])


def _execute_simulation(req: SimulationRequest) -> SimulationResponse:
    """Shared execution helper for running or stepping a simulation request."""
    scenario = db_get_scenario(req.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail=f"Scenario '{req.scenario_id}' not found")

    initial_disruptions = resolve_scenario_disruptions(
        scenario_id=req.scenario_id,
        region=req.region,
        default_disruptions=list(scenario["initial_disruptions"]),
        cyclone_severity=req.cyclone_severity,
        surge_radius_km=req.surge_radius_km,
    )

    if req.manual_fault_id and req.manual_fault_id not in initial_disruptions:
        initial_disruptions.append(req.manual_fault_id)
    if req.manual_fault_ids:
        for m_id in req.manual_fault_ids:
            if m_id not in initial_disruptions:
                initial_disruptions.append(m_id)

    if req.repaired_ids:
        initial_disruptions = [d for d in initial_disruptions if d not in req.repaired_ids]

    target_region = req.region.lower() if req.region and req.region.lower() != "all" else None
    assets_raw = db_get_all_assets(region=target_region)

    # Include session-scoped custom field incidents matching region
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

    engine = CascadeSimulationEngine(assets_raw, scoped_edges)
    result = engine.run_simulation(
        initial_disrupted_ids=initial_disruptions,
        time_hour=req.time_hour,
        manual_fault_ids=req.manual_fault_ids,
        repaired_ids=req.repaired_ids,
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
        assets=result["assets"],
        edges=scoped_edges,
    )


@router.get("/scenarios", response_model=List[ScenarioOut])
def list_scenarios():
    """Returns pre-configured disaster hazard scenarios."""
    return db_get_all_scenarios()


@router.get("/edges", response_model=List[EdgeOut])
def list_dependency_edges():
    """Returns all multi-sector infrastructure dependency edges."""
    return db_get_all_edges()


@router.post("/run", response_model=SimulationResponse)
def run_simulation(req: SimulationRequest):
    """
    Executes multi-sector cascade propagation using NetworkX.
    Synchronizes hazard shock, time degradation, and dependent service failures.
    """
    return _execute_simulation(req)


@router.post("/step", response_model=SimulationResponse)
def step_simulation(req: StepRequest):
    """Advances the simulation clock by delta_hours (clamped at 24h) and recalculates cascades."""
    next_hour = min(24, req.time_hour + req.delta_hours)
    stepped_req = req.model_copy(update={"time_hour": next_hour})
    return _execute_simulation(stepped_req)


@router.post("/reset", response_model=SimulationResponse)
def reset_simulation(region: Optional[str] = Query("bhimavaram", description="Region to reset to nominal baseline")):
    """Restores the selected region to the 100% nominal baseline state at T+0h."""
    return _execute_simulation(SimulationRequest(scenario_id="normal", region=region, time_hour=0))
