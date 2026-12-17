"""
DIGITWIN: Recovery Optimization & Multi-Resource Dispatch Engine
Formulates emergency crew and equipment allocation using Google OR-Tools
Mixed-Integer Linear Programming (MIP) with a transparent heuristic fallback.

Strategies:
1. bottleneck_cascade: Bottleneck Cascading Impact (Max Downstream Restorations)
2. life_safety: Life-Safety & Patient Vulnerability First (ICU / Dialysis / Water)
3. rapid_feasibility: Rapid Feasibility (Cost & Time Velocity)
4. balanced: Balanced Multi-Criteria Optimization
"""

import logging
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger("digitwin.optimizer")

# Try importing Google OR-Tools safely (handles missing wheel AND OS DLL policy blocks)
try:
    from ortools.linear_solver import pywraplp
    ORTOOLS_AVAILABLE = True
except (ImportError, OSError, Exception) as exc:
    pywraplp = None
    ORTOOLS_AVAILABLE = False
    logger.warning("Google OR-Tools unavailable (%s). Using transparent heuristic fallback.", exc)


STRATEGY_LABELS = [
    ("bottleneck_cascade", "Cascading Bottleneck Multiplier (Max Systemic Restoration)"),
    ("life_safety", "Life-Safety & Patient Vulnerability First (ICU / Dialysis / Water)"),
    ("rapid_feasibility", "Rapid Feasibility (Cost & Time Velocity)"),
    ("balanced", "Balanced Multi-Criteria Optimization"),
]
VALID_STRATEGIES = {s[0] for s in STRATEGY_LABELS}


class RecoveryOptimizer:
    """Multi-resource recovery dispatch optimizer (OR-Tools MIP + Greedy Heuristic)."""

    def __init__(self, assets: List[Dict[str, Any]], graph_engine):
        self.assets = assets
        self.graph_engine = graph_engine

    def _determine_requirements(self, asset: Dict[str, Any]) -> Dict[str, int]:
        """Calculates specific crew and equipment requirements for repairing an asset."""
        sector = asset.get("sector", "GEN")
        crit = int(asset.get("criticality", 3))
        name = asset.get("name", "").lower()

        req = {
            "teams": 1,
            "techs": 2,
            "vehicles": 1,
            "heavy": 0,
            "pumps": 0,
            "generators": 0,
        }

        if sector == "PWR":
            req["techs"] = 3 if crit >= 4 else 2
            req["heavy"] = 1 if crit == 5 else 0
            req["generators"] = 1 if crit >= 4 else 0
        elif sector == "WTR":
            req["pumps"] = 1
            req["techs"] = 2
            req["heavy"] = 1 if ("gate" in name or "treatment" in name) else 0
        elif sector == "MED":
            req["teams"] = 2 if crit == 5 else 1
            req["techs"] = 2
            req["generators"] = 1
        elif sector == "TEL":
            req["techs"] = 2
            req["teams"] = 1
        elif sector == "TRN":
            req["teams"] = 2 if crit >= 4 else 1
            req["heavy"] = 1 if ("bridge" in name or crit >= 4) else 0
            req["vehicles"] = 2 if "depot" in name else 1

        return req

    def _get_action_name(self, asset: Dict[str, Any]) -> str:
        sector = asset.get("sector", "GEN")
        name = asset.get("name", "Asset")
        if sector == "PWR":
            return f"Deploy High-Voltage Substation Restoration Crew to {name}"
        if sector == "WTR":
            return f"Dispatch Auxiliary Dewatering Pump & Sanitize Inflow at {name}"
        if sector == "MED":
            return f"Dispatch 500kW Trailer Generator & Fuel Logistics to {name}"
        if sector == "TEL":
            return f"Deploy Emergency Cellular-On-Wheels (COW) Unit to {name}"
        if sector == "TRN":
            return f"Clear Debris & Establish Green Arterial Corridor at {name}"
        return f"Dispatch Rapid Repair Team to {name}"

    def _get_rationale(self, asset: Dict[str, Any], downstream_count: int, strategy: str) -> str:
        sector = asset.get("sector", "GEN")
        crit = asset.get("criticality", 3)

        if strategy == "life_safety":
            if sector == "MED":
                return "Highest patient life-safety priority: prevents ICU blackout and protects surgical capacity."
            if sector == "WTR":
                return "Essential potable water source: sustains sanitation and feeds hospital dialysis units."
            return f"High criticality ({crit}/5) infrastructure protecting public safety."

        if strategy == "rapid_feasibility":
            return f"High recovery velocity: estimated {asset.get('repair_time_hrs', 4)}h repair with compact resource footprint."

        if strategy == "balanced":
            return f"Balanced priority across tier-{crit} criticality, {downstream_count} dependents, and shift time."

        if downstream_count > 0:
            return f"Key systemic bottleneck: unblocks {downstream_count} downstream dependent facilities across the region."
        return f"Direct physical restoration for {sector} sector asset ({crit}/5 criticality)."

    def _score_candidates(self, candidates: List[Dict[str, Any]], strategy: str) -> List[Dict[str, Any]]:
        """Scores and decorates all disrupted/at-risk/degraded candidates for a given strategy."""
        disrupted_ids = {a["id"] for a in self.assets if a.get("status") == "disrupted"}
        scored_items: List[Dict[str, Any]] = []

        for a in candidates:
            downstream = self.graph_engine.get_downstream_beneficiaries(a["id"])
            downstream_count = len(downstream)
            downstream_crit_sum = sum(
                int(self.graph_engine.raw_assets.get(d_id, {}).get("criticality", 3))
                for d_id in downstream
            )

            crit = int(a.get("criticality", 3))
            cost = max(1, int(a.get("repair_cost", 40)))
            hours = max(1, int(a.get("repair_time_hrs", 4)))
            cap = float(a.get("operational_capacity", 0.0))
            reqs = self._determine_requirements(a)

            if strategy == "life_safety":
                sector_bonus = 40.0 if a.get("sector") == "MED" else (25.0 if a.get("sector") == "WTR" else 0.0)
                score = (crit * crit * 15.0) + sector_bonus + (downstream_count * 10.0)
            elif strategy == "rapid_feasibility":
                efficiency = ((crit * 20.0) + (downstream_count * 15.0)) / max(1, hours * cost)
                score = efficiency * 1000.0
            elif strategy == "balanced":
                score = (crit * 20.0) + (downstream_count * 18.0) + (downstream_crit_sum * 4.0) - (hours * 1.5)
            else:
                score = float((crit * 15.0) + (downstream_count * 20.0) + (downstream_crit_sum * 6.0))

            # Check if any disrupted bridge/access asset blocks crew transit to this node
            access_blockers = [
                b_id for b_id in (a.get("access_blocked_by") or [])
                if b_id in disrupted_ids and b_id != a["id"]
            ]

            efficiency_ratio = round(score / cost, 2)
            rationale = self._get_rationale(a, downstream_count, strategy)

            scored_items.append({
                "asset_id": a["id"],
                "asset_name": a["name"],
                "sector": a.get("sector", "GEN"),
                "region": a.get("region", "bhimavaram"),
                "criticality": crit,
                "lost_capacity_pct": max(0.0, 100.0 - cap),
                "restoration_score": round(score, 1),
                "downstream_beneficiaries_count": downstream_count,
                "repair_cost": cost,
                "repair_time_hrs": hours,
                "cost_efficiency_ratio": efficiency_ratio,
                "recommended_action": self._get_action_name(a),
                "required_teams": reqs["teams"],
                "required_techs": reqs["techs"],
                "required_vehicles": reqs["vehicles"],
                "required_heavy": reqs["heavy"],
                "required_pumps": reqs["pumps"],
                "required_generators": reqs["generators"],
                "access_blockers": access_blockers,
                "priority_rationale": rationale,
            })

        scored_items.sort(key=lambda item: item["restoration_score"], reverse=True)
        return scored_items

    def _allocate_for_strategy(
        self,
        candidates: List[Dict[str, Any]],
        resources: Dict[str, int],
        strategy: str,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, int], Dict[str, int], str]:
        """Runs MIP or transparent greedy knapsack allocation for a single strategy."""
        scored_items = self._score_candidates(candidates, strategy)
        max_shift_hours = max(1, int(resources.get("max_shift_hours", 24)))
        avail = {k: max(0, int(resources.get(k, 0))) for k in ("teams", "techs", "vehicles", "heavy", "pumps", "generators")}
        id_to_index = {item["asset_id"]: idx for idx, item in enumerate(scored_items)}

        solver_used = "DigiTwin Heuristic Priority Knapsack (OR-Tools native engine unavailable)"
        feasible_indices = set()
        solved_by_ortools = False

        if ORTOOLS_AVAILABLE and pywraplp is not None and scored_items:
            solver = pywraplp.Solver.CreateSolver("SCIP") or pywraplp.Solver.CreateSolver("CBC")
            if solver:
                n = len(scored_items)
                x = [solver.BoolVar(f"x_{i}") for i in range(n)]

                # Multi-resource capacity constraints
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_teams"] for i in range(n)]) <= avail["teams"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_techs"] for i in range(n)]) <= avail["techs"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_vehicles"] for i in range(n)]) <= avail["vehicles"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_heavy"] for i in range(n)]) <= avail["heavy"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_pumps"] for i in range(n)]) <= avail["pumps"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_generators"] for i in range(n)]) <= avail["generators"])

                # Shift window and access precedence constraints
                for i, item in enumerate(scored_items):
                    if item["repair_time_hrs"] > max_shift_hours:
                        solver.Add(x[i] == 0)
                    for b_id in item["access_blockers"]:
                        if b_id in id_to_index:
                            solver.Add(x[i] <= x[id_to_index[b_id]])

                objective = solver.Objective()
                for i in range(n):
                    objective.SetCoefficient(x[i], scored_items[i]["restoration_score"])
                objective.SetMaximization()

                status = solver.Solve()
                if status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
                    solved_by_ortools = True
                    solver_used = "Google OR-Tools MIP Solver (SCIP/CBC Branch & Bound)"
                    for i in range(n):
                        if x[i].solution_value() > 0.5:
                            feasible_indices.add(i)

        allocated = {k: 0 for k in avail}

        if not solved_by_ortools:
            # Transparent heuristic fallback: evaluate bridges first if they unblock damaged sites, then sorted score
            order = sorted(
                range(len(scored_items)),
                key=lambda i: (
                    -sum(1 for other in scored_items if scored_items[i]["asset_id"] in other["access_blockers"]),
                    -scored_items[i]["restoration_score"],
                ),
            )
            scheduled_ids = set()
            for i in order:
                item = scored_items[i]
                if item["repair_time_hrs"] > max_shift_hours:
                    continue
                if any(b_id not in scheduled_ids and b_id in id_to_index for b_id in item["access_blockers"]):
                    continue
                can_allocate = (
                    item["required_teams"] <= avail["teams"] - allocated["teams"]
                    and item["required_techs"] <= avail["techs"] - allocated["techs"]
                    and item["required_vehicles"] <= avail["vehicles"] - allocated["vehicles"]
                    and item["required_heavy"] <= avail["heavy"] - allocated["heavy"]
                    and item["required_pumps"] <= avail["pumps"] - allocated["pumps"]
                    and item["required_generators"] <= avail["generators"] - allocated["generators"]
                )
                if can_allocate:
                    feasible_indices.add(i)
                    scheduled_ids.add(item["asset_id"])
                    allocated["teams"] += item["required_teams"]
                    allocated["techs"] += item["required_techs"]
                    allocated["vehicles"] += item["required_vehicles"]
                    allocated["heavy"] += item["required_heavy"]
                    allocated["pumps"] += item["required_pumps"]
                    allocated["generators"] += item["required_generators"]
        else:
            for i in feasible_indices:
                item = scored_items[i]
                allocated["teams"] += item["required_teams"]
                allocated["techs"] += item["required_techs"]
                allocated["vehicles"] += item["required_vehicles"]
                allocated["heavy"] += item["required_heavy"]
                allocated["pumps"] += item["required_pumps"]
                allocated["generators"] += item["required_generators"]

        scheduled_asset_ids = {scored_items[i]["asset_id"] for i in feasible_indices}
        for i, item in enumerate(scored_items):
            is_feas = i in feasible_indices
            item["is_feasible"] = is_feas
            if not is_feas:
                unmet_blockers = [b for b in item["access_blockers"] if b not in scheduled_asset_ids]
                missing = []
                if item["repair_time_hrs"] > max_shift_hours:
                    missing.append(f"Shift>{max_shift_hours}h")
                if item["required_teams"] > (avail["teams"] - allocated["teams"]):
                    missing.append("Teams")
                if item["required_techs"] > (avail["techs"] - allocated["techs"]):
                    missing.append("Techs")
                if item["required_vehicles"] > (avail["vehicles"] - allocated["vehicles"]):
                    missing.append("Vehicles")
                if item["required_heavy"] > (avail["heavy"] - allocated["heavy"]):
                    missing.append("Heavy Equip")
                if item["required_pumps"] > (avail["pumps"] - allocated["pumps"]):
                    missing.append("Pumps")
                if item["required_generators"] > (avail["generators"] - allocated["generators"]):
                    missing.append("Generators")

                if unmet_blockers:
                    item["blocked_reason"] = f"Access restricted: Clear {', '.join(unmet_blockers)} first"
                elif missing:
                    item["blocked_reason"] = f"Resource limit reached: Missing {', '.join(missing)}"
                else:
                    item["blocked_reason"] = "Resource capacity reached for current operational shift"
            else:
                item["blocked_reason"] = None

        scored_items.sort(key=lambda s: (not s["is_feasible"], -s["restoration_score"]))
        for rank, item in enumerate(scored_items, start=1):
            item["priority_rank"] = rank

        remaining = {k: max(0, avail[k] - allocated[k]) for k in avail}
        return scored_items, allocated, remaining, solver_used

    def solve_recovery_plan(
        self,
        resources: Optional[Dict[str, int]] = None,
        strategy: str = "bottleneck_cascade",
    ) -> Dict[str, Any]:
        """Solves the multi-resource recovery prioritization plan and compares all 4 strategies."""
        if strategy not in VALID_STRATEGIES:
            raise ValueError(f"Invalid recovery strategy '{strategy}'. Supported: {sorted(VALID_STRATEGIES)}")
        if resources is None:
            resources = {
                "teams": 6,
                "techs": 12,
                "vehicles": 8,
                "heavy": 3,
                "pumps": 4,
                "generators": 4,
                "max_shift_hours": 24,
            }

        candidates = [a for a in self.assets if a.get("status") in ("disrupted", "at_risk", "degraded")]
        avail_clean = {k: max(0, int(resources.get(k, 0))) for k in ("teams", "techs", "vehicles", "heavy", "pumps", "generators")}

        if not candidates:
            engine_label = (
                "Google OR-Tools MIP Solver (SCIP/CBC Branch & Bound)"
                if ORTOOLS_AVAILABLE
                else "DigiTwin Heuristic Priority Knapsack (OR-Tools native engine unavailable)"
            )
            return {
                "total_actions_queued": 0,
                "feasible_actions_count": 0,
                "blocked_actions_count": 0,
                "estimated_total_cost": 0,
                "estimated_total_hours": 0,
                "solver_engine": engine_label,
                "active_strategy": strategy,
                "allocated_resources": {k: 0 for k in avail_clean},
                "remaining_resources": avail_clean,
                "actions": [],
                "strategy_comparisons": self._compute_strategy_comparisons(candidates, resources),
            }

        scored_items, allocated, remaining, solver_used = self._allocate_for_strategy(candidates, resources, strategy)

        feasible_items = [item for item in scored_items if item["is_feasible"]]
        feasible_count = len(feasible_items)
        blocked_count = len(scored_items) - feasible_count
        tot_cost = sum(item["repair_cost"] for item in feasible_items)
        # Parallel makespan estimate: longest critical task vs crew effort divided by teams
        parallel_hours = max((item["repair_time_hrs"] for item in feasible_items), default=0)

        strategy_comparisons = self._compute_strategy_comparisons(candidates, resources)

        # Strip internal helper keys before returning Pydantic response
        clean_actions = []
        for item in scored_items:
            action_copy = {k: v for k, v in item.items() if k not in ("criticality", "lost_capacity_pct", "access_blockers")}
            clean_actions.append(action_copy)

        return {
            "total_actions_queued": len(clean_actions),
            "feasible_actions_count": feasible_count,
            "blocked_actions_count": blocked_count,
            "estimated_total_cost": tot_cost,
            "estimated_total_hours": parallel_hours,
            "solver_engine": solver_used,
            "active_strategy": strategy,
            "allocated_resources": allocated,
            "remaining_resources": remaining,
            "actions": clean_actions,
            "strategy_comparisons": strategy_comparisons,
        }

    def _compute_strategy_comparisons(
        self,
        candidates: List[Dict[str, Any]],
        resources: Dict[str, int],
    ) -> List[Dict[str, Any]]:
        """Evaluates all 4 strategies against the active candidates and resource constraints."""
        total_weight = sum(int(a.get("criticality", 3)) for a in self.assets) or 1
        comparisons = []

        for strat_key, strat_label in STRATEGY_LABELS:
            if not candidates:
                comparisons.append({
                    "strategy_id": strat_key,
                    "strategy_name": strat_label,
                    "restored_assets_count": 0,
                    "projected_resilience_gain": "+0.0%",
                    "estimated_repair_hours": "0 hrs",
                    "estimated_cost_k": "$0k",
                })
                continue

            items, _, _, _ = self._allocate_for_strategy(candidates, resources, strat_key)
            feasible = [i for i in items if i["is_feasible"]]
            restored_weight = sum(
                i["criticality"] * (i["lost_capacity_pct"] / 100.0) for i in feasible
            )
            gain_pct = round((restored_weight / total_weight) * 100.0, 1)
            est_hrs = max((i["repair_time_hrs"] for i in feasible), default=0)
            est_cost = sum(i["repair_cost"] for i in feasible)

            comparisons.append({
                "strategy_id": strat_key,
                "strategy_name": strat_label,
                "restored_assets_count": len(feasible),
                "projected_resilience_gain": f"+{gain_pct}%",
                "estimated_repair_hours": f"{est_hrs} hrs",
                "estimated_cost_k": f"${est_cost}k",
            })

        return comparisons
