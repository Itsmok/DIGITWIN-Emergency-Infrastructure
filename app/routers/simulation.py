from fastapi import APIRouter, HTTPException
from typing import List
from app.database import db_get_all_assets, db_get_all_edges, db_get_all_scenarios, db_get_scenario
from app.schemas import ScenarioOut, SimulationRequest, SimulationResponse, EdgeOut
from app.core.graph_engine import CascadeSimulationEngine

router = APIRouter(prefix="/simulation", tags=["Simulation"])

@router.get("/scenarios", response_model=List[ScenarioOut])
def list_scenarios():
    return db_get_all_scenarios()

@router.get("/edges", response_model=List[EdgeOut])
def list_dependency_edges():
    return db_get_all_edges()

@router.post("/run", response_model=SimulationResponse)
def run_simulation(req: SimulationRequest):
    scenario = db_get_scenario(req.scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    initial_disruptions = list(scenario["initial_disruptions"])
    if req.manual_fault_id and req.manual_fault_id not in initial_disruptions:
        initial_disruptions.append(req.manual_fault_id)
    if req.manual_fault_ids:
        for m_id in req.manual_fault_ids:
            if m_id not in initial_disruptions:
                initial_disruptions.append(m_id)
    if req.repaired_ids:
        initial_disruptions = [d for d in initial_disruptions if d not in req.repaired_ids]

    assets_raw = db_get_all_assets()
    edges_raw = db_get_all_edges()

    engine = CascadeSimulationEngine(assets_raw, edges_raw)
    result = engine.run_simulation(initial_disruptions, time_hour=req.time_hour)

    return SimulationResponse(
        scenario_name=scenario["name"],
        sim_time_hour=req.time_hour,
        resilience_score=result["resilience_score"],
        operational_count=result["operational_count"],
        at_risk_count=result["at_risk_count"],
        disrupted_count=result["disrupted_count"],
        compute_time_ms=result["compute_time_ms"],
        assets=result["assets"],
        edges=edges_raw
    )
