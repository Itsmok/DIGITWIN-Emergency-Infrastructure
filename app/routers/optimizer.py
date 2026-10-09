from typing import Optional
from fastapi import APIRouter, Query
from app.database import db_get_all_assets, db_get_all_edges, db_get_scenario
from app.schemas import OptimizationResponse
from app.core.graph_engine import CascadeSimulationEngine
from app.core.optimizer import RecoveryOptimizer

router = APIRouter(prefix="/optimizer", tags=["Optimizer"])

@router.post("/solve", response_model=OptimizationResponse)
def solve_recovery_plan(
    scenario_id: str = Query("flood", description="Active disaster scenario"),
    time_hour: int = Query(0, description="Simulation time tick"),
    budget: int = Query(500, description="Crew budget limit"),
    fault_ids: Optional[str] = Query(None, description="Comma-separated manual fault asset IDs"),
    repaired_ids: Optional[str] = Query(None, description="Comma-separated repaired asset IDs")
):
    scenario = db_get_scenario(scenario_id)
    disruptions = list(scenario["initial_disruptions"]) if scenario else ["pwr-1", "wtr-1"]

    if fault_ids:
        for f_id in fault_ids.split(","):
            f_clean = f_id.strip()
            if f_clean and f_clean not in disruptions:
                disruptions.append(f_clean)

    if repaired_ids:
        rep_list = [r.strip() for r in repaired_ids.split(",") if r.strip()]
        disruptions = [d for d in disruptions if d not in rep_list]

    assets_raw = db_get_all_assets()
    edges_raw = db_get_all_edges()

    engine = CascadeSimulationEngine(assets_raw, edges_raw)
    sim_result = engine.run_simulation(disruptions, time_hour=time_hour)

    optimizer = RecoveryOptimizer(sim_result["assets"], engine)
    plan = optimizer.solve_recovery_plan(max_crew_budget=budget)

    return plan
