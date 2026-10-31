"""
DIGITWIN: Recovery Optimization REST API Router
Endpoints for Mixed-Integer Programming (MIP) recovery dispatch and strategic decision-support.
"""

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
    region: str = Query("bhimavaram", description="Geographical district/region"),
    strategy: str = Query("bottleneck_cascade", description="Optimization strategy: bottleneck_cascade, life_safety, rapid_feasibility, balanced"),
    time_hour: int = Query(0, description="Simulation time tick (hours)"),
    teams: int = Query(6, ge=0, description="Available emergency repair teams"),
    techs: int = Query(12, ge=0, description="Available specialist technicians"),
    vehicles: int = Query(8, ge=0, description="Available utility/emergency vehicles"),
    heavy: int = Query(3, ge=0, description="Available heavy engineering units (cranes/dozers)"),
    pumps: int = Query(4, ge=0, description="Available dewatering pump trailers"),
    generators: int = Query(4, ge=0, description="Available mobile trailer generators"),
    max_shift_hours: int = Query(24, ge=1, description="Operational recovery window in hours"),
    fault_ids: Optional[str] = Query(None, description="Comma-separated manual fault asset IDs"),
    repaired_ids: Optional[str] = Query(None, description="Comma-separated repaired asset IDs")
):
    """
    Computes an optimal recovery action queue using Google OR-Tools MIP solver
    under multi-resource constraints.
    """
    scenario = db_get_scenario(scenario_id)
    disruptions = list(scenario["initial_disruptions"]) if scenario else ["pwr-1", "wtr-1"]

    manual_fault_list = [f.strip() for f in fault_ids.split(",") if f.strip()] if fault_ids else []
    rep_list = [r.strip() for r in repaired_ids.split(",") if r.strip()] if repaired_ids else []

    target_region = region.lower() if region and region.lower() != "all" else None
    assets_raw = db_get_all_assets(region=target_region)
    edges_raw = db_get_all_edges()

    asset_ids_in_scope = set(a["id"] for a in assets_raw)
    scoped_edges = [
        e for e in edges_raw
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope and
           (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    engine = CascadeSimulationEngine(assets_raw, scoped_edges)
    sim_result = engine.run_simulation(
        initial_disrupted_ids=disruptions,
        time_hour=time_hour,
        manual_fault_ids=manual_fault_list,
        repaired_ids=rep_list
    )

    resources_dict = {
        "teams": teams,
        "techs": techs,
        "vehicles": vehicles,
        "heavy": heavy,
        "pumps": pumps,
        "generators": generators,
        "max_shift_hours": max_shift_hours
    }

    optimizer = RecoveryOptimizer(sim_result["assets"], engine)
    plan = optimizer.solve_recovery_plan(resources=resources_dict, strategy=strategy)

    return plan
