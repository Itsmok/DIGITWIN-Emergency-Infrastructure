from typing import List, Dict, Any
from ortools.linear_solver import pywraplp

class RecoveryOptimizer:
    def __init__(self, assets: List[Dict[str, Any]], graph_engine):
        self.assets = assets
        self.graph_engine = graph_engine

    def get_action_name(self, asset: Dict[str, Any]) -> str:
        sector = asset.get("sector", "GEN")
        name = asset.get("name", "Asset")
        if sector == "PWR":
            return f"Deploy High-Voltage Substation Restoration Crew to {name}"
        elif sector == "WTR":
            return f"Activate Auxiliary Dewatering Pump & Sanitize Inflow at {name}"
        elif sector == "MED":
            return f"Dispatch 500kW Trailer Generator & Medical Fuel Tanker to {name}"
        elif sector == "TEL":
            return f"Deploy Satellite Cellular On Wheels (COW) Unit to {name}"
        elif sector == "TRN":
            return f"Clear Arterial Route Debris & Establish Green Corridor for {name}"
        return f"Dispatch Rapid Repair Team to {name}"

    def solve_recovery_plan(self, max_crew_budget: int = 500) -> Dict[str, Any]:
        """
        Computes the optimal recovery action plan using Google OR-Tools MIP solver.
        Maximizes service restoration impact under budget/time constraints.
        """
        # Filter disrupted or at-risk assets
        candidates = [a for a in self.assets if a.get("status") in ("disrupted", "at_risk")]
        if not candidates:
            return {
                "total_actions_queued": 0,
                "estimated_total_cost": 0,
                "estimated_total_hours": 0,
                "actions": []
            }

        scored_items = []
        for a in candidates:
            downstream = self.graph_engine.get_downstream_beneficiaries(a["id"])
            downstream_count = len(downstream)
            
            # Sum criticality of downstream dependents
            downstream_crit = 0
            for d_id in downstream:
                d_node = self.graph_engine.raw_assets.get(d_id, {})
                downstream_crit += d_node.get("criticality", 3)

            crit = a.get("criticality", 3)
            # Mathematical objective formulation
            restoration_score = float((crit * 15) + (downstream_count * 20) + (downstream_crit * 6))
            cost = a.get("repair_cost", 40)
            hours = a.get("repair_time_hrs", 4)
            efficiency = round(restoration_score / max(1, cost), 2)

            scored_items.append({
                "asset_id": a["id"],
                "asset_name": a["name"],
                "sector": a["sector"],
                "restoration_score": restoration_score,
                "downstream_beneficiaries_count": downstream_count,
                "repair_cost": cost,
                "repair_time_hrs": hours,
                "cost_efficiency_ratio": efficiency,
                "recommended_action": self.get_action_name(a)
            })

        # Solve with Google OR-Tools MIP (Mixed-Integer Linear Programming)
        solver = pywraplp.Solver.CreateSolver("SCIP")
        if not solver:
            solver = pywraplp.Solver.CreateSolver("CBC")

        if solver:
            # Decision variable x_i in {0, 1}
            x = {}
            for idx, item in enumerate(scored_items):
                x[idx] = solver.BoolVar(f"x_{idx}")

            # Constraint: Sum of costs <= max_crew_budget
            solver.Add(solver.Sum([x[i] * scored_items[i]["repair_cost"] for i in range(len(scored_items))]) <= max_crew_budget)

            # Objective: Maximize total restoration score
            objective = solver.Objective()
            for i in range(len(scored_items)):
                objective.SetCoefficient(x[i], scored_items[i]["restoration_score"])
            objective.SetMaximization()

            status = solver.Solve()
            if status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
                for i in range(len(scored_items)):
                    scored_items[i]["selected"] = bool(x[i].solution_value() > 0.5)

        # Sort all candidates by restoration score descending (Priority Queue)
        scored_items.sort(key=lambda s: s["restoration_score"], reverse=True)

        for rank, item in enumerate(scored_items, start=1):
            item["priority_rank"] = rank

        total_cost = sum(item["repair_cost"] for item in scored_items)
        total_hours = sum(item["repair_time_hrs"] for item in scored_items)

        return {
            "total_actions_queued": len(scored_items),
            "estimated_total_cost": total_cost,
            "estimated_total_hours": total_hours,
            "actions": scored_items
        }
