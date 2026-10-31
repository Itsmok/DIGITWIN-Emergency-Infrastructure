"""
DIGITWIN: Simulation REST API Router
Endpoints for executing topological cascade simulations, time-stepping,
and querying disaster hazard scenarios.
"""

from fastapi import APIRouter, HTTPException
from typing import List
from app.database import db_get_all_assets, db_get_all_edges, db_get_all_scenarios, db_get_scenario
from app.schemas import ScenarioOut, SimulationRequest, SimulationResponse, EdgeOut
from app.core.graph_engine import CascadeSimulationEngine

router = APIRouter(prefix="/simulation", tags=["Simulation"])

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
    scenario = db_get_scenario(req.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    initial_disruptions = list(scenario["initial_disruptions"])

    # Coastal Cyclone configurable adjustments
    if req.scenario_id == "cyclone":
        if req.cyclone_severity == "cat1":
            initial_disruptions = ["tel-3", "trn-2"]
        elif req.cyclone_severity == "cat3":
            initial_disruptions = ["pwr-2", "tel-1"]
        else:  # cat4
            initial_disruptions = ["pwr-2", "tel-1", "trn-3"]

    # Incorporate manual tabletop faults
    if req.manual_fault_id and req.manual_fault_id not in initial_disruptions:
        initial_disruptions.append(req.manual_fault_id)
    if req.manual_fault_ids:
        for m_id in req.manual_fault_ids:
            if m_id not in initial_disruptions:
                initial_disruptions.append(m_id)

    # Exclude repaired nodes
    if req.repaired_ids:
        initial_disruptions = [d for d in initial_disruptions if d not in req.repaired_ids]

    # Regional asset filtering
    target_region = req.region.lower() if req.region and req.region.lower() != "all" else None
    assets_raw = db_get_all_assets(region=target_region)
    edges_raw = db_get_all_edges()

    # Filter edges to only include nodes present in the target region
    asset_ids_in_scope = set(a["id"] for a in assets_raw)
    scoped_edges = [
        e for e in edges_raw
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope and
           (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    engine = CascadeSimulationEngine(assets_raw, scoped_edges)
    result = engine.run_simulation(
        initial_disrupted_ids=initial_disruptions,
        time_hour=req.time_hour,
        manual_fault_ids=req.manual_fault_ids,
        repaired_ids=req.repaired_ids
    )

    return SimulationResponse(
        scenario_name=scenario["name"],
        region=req.region or "bhimavaram",
        sim_time_hour=req.time_hour,
        resilience_score=result["resilience_score"],
        operational_count=result["operational_count"],
        at_risk_count=result["at_risk_count"],
        disrupted_count=result["disrupted_count"],
        compute_time_ms=result["compute_time_ms"],
        assets=result["assets"],
        edges=scoped_edges
    )
