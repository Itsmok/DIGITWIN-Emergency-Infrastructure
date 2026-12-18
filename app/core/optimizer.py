"""
DIGITWIN: Recovery Optimization & Multi-Resource Dispatch Engine (Phase 2 M2.3)
Formulates emergency crew and equipment allocation using Google OR-Tools
Mixed-Integer Linear Programming (MIP) with a deterministic heuristic fallback,
precedence-aware RCPSP makespan scheduling, and closed-loop post-repair cascade uplift.

Strategies:
1. bottleneck_cascade: Bottleneck Cascading Impact (Max Downstream Restorations)
2. life_safety: Life-Safety & Patient Vulnerability First (ICU / Dialysis / Water)
3. rapid_feasibility: Rapid Feasibility (Cost & Time Velocity)
4. balanced: Balanced Multi-Criteria Optimization

Scientific Honesty Notice:
- Repair durations (repair_time_hrs), equipment requirements, costs, and objective weights
  are synthetic demonstration parameters requiring APSDMA / line-department calibration.
- Heuristic fallback solutions are explicitly marked suboptimal (is_mathematically_optimal=False).
"""

import logging
import os
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("digitwin.optimizer")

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
RESOURCE_KEYS = ("teams", "techs", "vehicles", "heavy", "pumps", "generators")


def compute_network_resilience_pct(assets: List[Dict[str, Any]]) -> float:
    """Computes continuous criticality-weighted network resilience in [0.0, 100.0]."""
    total_weight = sum(max(1, int(a.get("criticality", 3))) for a in assets)
    if total_weight <= 0:
        return 0.0
    weighted_health = sum(
        max(1, int(a.get("criticality", 3))) * (max(0.0, min(100.0, float(a.get("operational_capacity", 100.0)))) / 100.0)
        for a in assets
    )
    return round(max(0.0, min(100.0, (weighted_health / total_weight) * 100.0)), 1)


class RecoveryOptimizer:
    """Multi-resource recovery dispatch optimizer with closed-loop cascade uplift & precedence scheduling."""

    def __init__(
        self,
        assets: List[Dict[str, Any]],
        graph_engine: Any,
        simulation_context: Optional[Dict[str, Any]] = None,
    ):
        self.assets = assets
        self.graph_engine = graph_engine
        self._sim_ctx = simulation_context or getattr(graph_engine, "last_run_params", None)

    def _determine_requirements(self, asset: Dict[str, Any]) -> Dict[str, int]:
        """Calculates synthetic crew and equipment requirements per sector/criticality."""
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
        if sector == "TRN":
            req["teams"] = 2 if crit >= 4 else 1
            req["heavy"] = 1 if ("bridge" in name or crit >= 4) else 0
            req["vehicles"] = 2 if "depot" in name else 1

        mult = asset.get("resource_req_multiplier")
        if mult is not None:
            m = max(0.1, float(mult))
            if abs(m - 1.0) > 1e-6:
                for k in RESOURCE_KEYS:
                    if req[k] > 0:
                        req[k] = max(1, int(round(req[k] * m)))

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

    def _get_rationale(
        self,
        asset: Dict[str, Any],
        downstream_ids: List[str],
        strategy: str,
        access_blockers: List[str],
    ) -> str:
        sector = asset.get("sector", "GEN")
        crit = int(asset.get("criticality", 3))
        cap = float(asset.get("operational_capacity", 0.0))
        d_cnt = len(downstream_ids)
        hours = int(asset.get("repair_time_hrs", 4))

        d_sectors = sorted({
            self.graph_engine.raw_assets[d].get("sector", "GEN")
            for d in downstream_ids
            if d in self.graph_engine.raw_assets
        })
        sector_txt = f" ({', '.join(d_sectors)})" if d_sectors else ""
        blocker_note = f" Prerequisite: clear access blocker {', '.join(access_blockers)} first." if access_blockers else ""

        if strategy == "life_safety":
            prefix = (
                "Life-safety priority (MED/ICU)"
                if sector == "MED"
                else ("Potable/Dialysis water priority" if sector == "WTR" else f"Tier-{crit}/5 critical support")
            )
            return f"{prefix}: capacity {cap:.0f}% -> 100%; supports {d_cnt} downstream service(s){sector_txt}.{blocker_note}"

        if strategy == "rapid_feasibility":
            return f"High recovery velocity ({hours}h MTTR, tier {crit}/5): unlocks {d_cnt} service(s){sector_txt}.{blocker_note}"

        if strategy == "balanced":
            return f"Balanced tier-{crit}/5 priority ({hours}h, capacity {cap:.0f}%): supports {d_cnt} downstream service(s){sector_txt}.{blocker_note}"

        if d_cnt > 0:
            return f"Systemic bottleneck (tier {crit}/5, {cap:.0f}% cap): unlocks {d_cnt} downstream service(s){sector_txt}.{blocker_note}"
        return f"Direct restoration for tier-{crit}/5 {sector} asset ({cap:.0f}% -> 100%, {hours}h MTTR).{blocker_note}"

    def _score_candidates(self, candidates: List[Dict[str, Any]], strategy: str) -> List[Dict[str, Any]]:
        """Scores and decorates disrupted/at-risk/degraded candidates deterministically."""
        disrupted_ids = {a["id"] for a in self.assets if a.get("status") == "disrupted"}
        scored_items: List[Dict[str, Any]] = []

        for a in sorted(candidates, key=lambda item: item["id"]):
            downstream = sorted(self.graph_engine.get_downstream_beneficiaries(a["id"]))
            downstream_count = len(downstream)
            downstream_crit_sum = sum(
                int(self.graph_engine.raw_assets.get(d_id, {}).get("criticality", 3))
                for d_id in downstream
            )
            downstream_services = [
                f"{self.graph_engine.raw_assets[d].get('name', d)} ({self.graph_engine.raw_assets[d].get('sector', 'GEN')})"
                for d in downstream[:8]
                if d in self.graph_engine.raw_assets
            ]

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

            access_blockers = sorted(
                b_id for b_id in (a.get("access_blocked_by") or [])
                if b_id in disrupted_ids and b_id != a["id"]
            )
            efficiency_ratio = round(score / cost, 2)
            rationale = self._get_rationale(a, downstream, strategy, access_blockers)

            scored_items.append({
                "asset_id": a["id"],
                "asset_name": a["name"],
                "sector": a.get("sector", "GEN"),
                "region": a.get("region", "bhimavaram"),
                "criticality": crit,
                "lost_capacity_pct": round(max(0.0, 100.0 - cap), 1),
                "direct_lost_capacity_pct": round(max(0.0, 100.0 - cap), 1),
                "restoration_score": round(score, 1),
                "downstream_beneficiaries_count": downstream_count,
                "downstream_services": downstream_services,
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

        scored_items.sort(key=lambda item: (-item["restoration_score"], item["asset_id"]))
        return scored_items

    def _schedule_feasible_tasks(
        self,
        scored_items: List[Dict[str, Any]],
        feasible_indices: set,
        avail: Dict[str, int],
        max_shift_hours: int,
    ) -> Tuple[Dict[str, Tuple[int, int]], int]:
        """
        Deterministic discrete-hour precedence + resource-pool scheduler over selected tasks.
        Assigns exact (scheduled_start_hr, scheduled_finish_hr) honoring access blockers and shift horizon.
        """
        selected = [scored_items[i] for i in sorted(feasible_indices)]
        if not selected:
            return {}, 0

        selected_ids = {item["asset_id"] for item in selected}
        blocker_freq = {
            item["asset_id"]: sum(1 for other in selected if item["asset_id"] in other["access_blockers"])
            for item in selected
        }
        queue = sorted(
            selected,
            key=lambda x: (-blocker_freq[x["asset_id"]], -x["restoration_score"], x["repair_time_hrs"], x["asset_id"]),
        )

        pool = dict(avail)
        running: List[Dict[str, Any]] = []
        finished: Dict[str, Tuple[int, int]] = {}
        remaining = list(queue)
        t = 0
        limit_t = max(max_shift_hours, sum(item["repair_time_hrs"] for item in selected))

        while (remaining or running) and t <= limit_t:
            # Release completed jobs at hour t
            still_running = []
            for job in running:
                if job["finish"] <= t:
                    it = job["item"]
                    pool["teams"] += it["required_teams"]
                    pool["techs"] += it["required_techs"]
                    pool["vehicles"] += it["required_vehicles"]
                    pool["heavy"] += it["required_heavy"]
                    pool["pumps"] += it["required_pumps"]
                    pool["generators"] += it["required_generators"]
                else:
                    still_running.append(job)
            running = still_running

            # Start all ready jobs whose access blockers finished <= t and resources fit
            next_remaining = []
            for item in remaining:
                blockers_in_plan = [b for b in item["access_blockers"] if b in selected_ids]
                blockers_done = all(b in finished and finished[b][1] <= t for b in blockers_in_plan)
                fits_pool = (
                    item["required_teams"] <= pool["teams"]
                    and item["required_techs"] <= pool["techs"]
                    and item["required_vehicles"] <= pool["vehicles"]
                    and item["required_heavy"] <= pool["heavy"]
                    and item["required_pumps"] <= pool["pumps"]
                    and item["required_generators"] <= pool["generators"]
                )
                if blockers_done and fits_pool:
                    start_hr = t
                    finish_hr = t + item["repair_time_hrs"]
                    finished[item["asset_id"]] = (start_hr, finish_hr)
                    pool["teams"] -= item["required_teams"]
                    pool["techs"] -= item["required_techs"]
                    pool["vehicles"] -= item["required_vehicles"]
                    pool["heavy"] -= item["required_heavy"]
                    pool["pumps"] -= item["required_pumps"]
                    pool["generators"] -= item["required_generators"]
                    running.append({"item": item, "finish": finish_hr})
                else:
                    next_remaining.append(item)
            remaining = next_remaining

            if not remaining and not running:
                break
            if running:
                t = min(job["finish"] for job in running)
            else:
                break

        makespan = max((fin for _, fin in finished.values()), default=0)
        return finished, makespan

    def _run_closed_loop_uplift(self, repaired_asset_ids: List[str]) -> Dict[str, Any]:
        """
        Re-runs complete CascadeSimulationEngine simulation with proposed repairs applied
        to compute net system resilience uplift, distinguishing direct vs indirect service recovery.
        """
        from app.core.graph_engine import CascadeSimulationEngine

        base_resilience = compute_network_resilience_pct(self.assets)
        if not repaired_asset_ids:
            return {
                "baseline_resilience_pct": base_resilience,
                "post_repair_resilience_pct": base_resilience,
                "net_resilience_gain_pct": 0.0,
                "direct_resilience_gain_pct": 0.0,
                "indirect_resilience_gain_pct": 0.0,
                "direct_restored_count": 0,
                "indirectly_restored_services_count": 0,
            }

        # Construct isolated engine instance so optimizer never mutates caller's snapshot
        base_engine = CascadeSimulationEngine(
            [dict(a) for a in self.graph_engine.raw_assets.values()],
            list(self.graph_engine.raw_edges),
            config=getattr(self.graph_engine, "config", None),
        )

        ctx = self._sim_ctx
        if ctx is not None:
            init_disrupted = list(ctx.get("initial_disrupted_ids") or ())
            t_hr = int(ctx.get("time_hour", 0))
            man_faults = list(ctx.get("manual_fault_ids") or ())
            prior_repaired = set(ctx.get("repaired_ids") or ())
            hazard_exp = ctx.get("hazard_exposure")
        else:
            # Infer root shock IDs cleanly from non-cascading direct failures if called standalone
            init_disrupted = []
            man_faults = []
            for a in self.assets:
                reason = (a.get("failure_reason") or "").lower()
                if "manual operator" in reason:
                    man_faults.append(a["id"])
                elif a.get("status") == "disrupted" and (
                    "direct" in reason
                    or "spatially exposed" in reason
                    or "cyclone" in reason
                    or "baseload" in reason
                    or a.get("dependency_chain") == [a["id"]]
                ):
                    init_disrupted.append(a["id"])
            t_hr = 0
            for a in self.assets:
                bcap = int(a.get("backup_cap_hours", 0))
                bleft = int(a.get("backup_hours_left", bcap))
                if a.get("status") != "disrupted" and bcap > bleft:
                    t_hr = max(t_hr, bcap - bleft)
            prior_repaired = set()
            hazard_exp = None

        combined_repairs = sorted(prior_repaired | set(repaired_asset_ids))
        after_sim = base_engine.run_simulation(
            initial_disrupted_ids=init_disrupted,
            time_hour=t_hr,
            manual_fault_ids=man_faults,
            repaired_ids=combined_repairs,
            hazard_exposure=hazard_exp,
        )

        total_weight = sum(max(1, int(a.get("criticality", 3))) for a in self.assets) or 1
        base_caps = {a["id"]: float(a.get("operational_capacity", 100.0)) for a in self.assets}
        after_caps = {a["id"]: float(a.get("operational_capacity", 100.0)) for a in after_sim["assets"]}
        repaired_set = set(repaired_asset_ids)

        direct_weight_delta = 0.0
        indirect_weight_delta = 0.0
        indirect_service_count = 0

        for a in self.assets:
            aid = a["id"]
            w = max(1, int(a.get("criticality", 3)))
            delta_cap = after_caps.get(aid, base_caps[aid]) - base_caps[aid]
            if aid in repaired_set:
                direct_weight_delta += w * (delta_cap / 100.0)
            else:
                indirect_weight_delta += w * (delta_cap / 100.0)
                if delta_cap > 0.05:
                    indirect_service_count += 1

        after_res = float(after_sim["resilience_score"])
        net_gain = round(after_res - base_resilience, 1)
        direct_gain = round((direct_weight_delta / total_weight) * 100.0, 1)
        indirect_gain = round((indirect_weight_delta / total_weight) * 100.0, 1)

        return {
            "baseline_resilience_pct": base_resilience,
            "post_repair_resilience_pct": after_res,
            "net_resilience_gain_pct": net_gain,
            "direct_resilience_gain_pct": direct_gain,
            "indirect_resilience_gain_pct": indirect_gain,
            "direct_restored_count": len(repaired_asset_ids),
            "indirectly_restored_services_count": indirect_service_count,
        }

    def allocate_for_strategy(
        self,
        candidates: List[Dict[str, Any]],
        resources: Dict[str, int],
        strategy: str,
        force_heuristic: bool = False,
        preferred_solver: Optional[str] = None,
        require_mip: bool = False,
    ) -> Dict[str, Any]:
        """Runs OR-Tools MIP (with precedence shift constraints) or heuristic allocation and evaluates closed-loop uplift."""
        scored_items = self._score_candidates(candidates, strategy)
        max_shift_hours = max(1, int(resources.get("max_shift_hours", 24)))
        avail = {k: max(0, int(resources.get(k, 0))) for k in RESOURCE_KEYS}
        id_to_index = {item["asset_id"]: idx for idx, item in enumerate(scored_items)}

        env_require_mip = os.getenv("DIGITWIN_REQUIRE_ORTOOLS") == "1"
        strict_mip = bool(require_mip or env_require_mip)

        solver_used = "DigiTwin Greedy Heuristic Knapsack (Suboptimal / Non-Optimal Fallback)"
        solver_backend = "heuristic"
        solver_version = None
        is_optimal = False
        opt_status = "HEURISTIC_ALLOCATED"
        feasible_indices = set()
        solved_by_ortools = False

        if not force_heuristic and ORTOOLS_AVAILABLE and pywraplp is not None and scored_items:
            if preferred_solver:
                req_backend = preferred_solver.strip().upper()
                solver = pywraplp.Solver.CreateSolver(req_backend)
                chosen_backend = req_backend if solver else None
            else:
                solver = pywraplp.Solver.CreateSolver("SCIP")
                if solver:
                    chosen_backend = "SCIP"
                else:
                    solver = pywraplp.Solver.CreateSolver("CBC")
                    chosen_backend = "CBC" if solver else None

            if solver and chosen_backend:
                try:
                    solver_version = solver.SolverVersion()
                except Exception:
                    solver_version = None
                n = len(scored_items)
                x = [solver.BoolVar(f"x_{i}") for i in range(n)]
                start_hr = [solver.NumVar(0.0, float(max_shift_hours), f"s_{i}") for i in range(n)]
                big_m = float(max_shift_hours + max((it["repair_time_hrs"] for it in scored_items), default=24))

                # Multi-resource availability caps
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_teams"] for i in range(n)]) <= avail["teams"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_techs"] for i in range(n)]) <= avail["techs"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_vehicles"] for i in range(n)]) <= avail["vehicles"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_heavy"] for i in range(n)]) <= avail["heavy"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_pumps"] for i in range(n)]) <= avail["pumps"])
                solver.Add(solver.Sum([x[i] * scored_items[i]["required_generators"] for i in range(n)]) <= avail["generators"])

                # Exact shift-horizon & repair precedence timing constraints
                for i, item in enumerate(scored_items):
                    dur = float(item["repair_time_hrs"])
                    if dur > max_shift_hours:
                        solver.Add(x[i] == 0)
                    solver.Add(start_hr[i] + dur * x[i] <= float(max_shift_hours))
                    for b_id in item["access_blockers"]:
                        if b_id in id_to_index:
                            b_idx = id_to_index[b_id]
                            b_dur = float(scored_items[b_idx]["repair_time_hrs"])
                            solver.Add(x[i] <= x[b_idx])
                            solver.Add(start_hr[i] >= start_hr[b_idx] + b_dur - big_m * (1.0 - x[i]))

                objective = solver.Objective()
                for i in range(n):
                    objective.SetCoefficient(x[i], scored_items[i]["restoration_score"])
                objective.SetMaximization()

                status = solver.Solve()
                if status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
                    solved_by_ortools = True
                    solver_backend = chosen_backend
                    is_optimal = status == pywraplp.Solver.OPTIMAL
                    opt_status = "OPTIMAL" if is_optimal else "FEASIBLE_APPROXIMATE"
                    solver_used = (
                        f"Google OR-Tools MIP Solver ({chosen_backend} Branch & Bound — Optimal)"
                        if is_optimal
                        else f"Google OR-Tools MIP Solver ({chosen_backend} Time-Bounded Feasible)"
                    )
                    for i in range(n):
                        if x[i].solution_value() > 0.5:
                            feasible_indices.add(i)

        if strict_mip and not force_heuristic and scored_items and not solved_by_ortools:
            raise RuntimeError(
                f"OR-Tools MIP solver required (preferred_solver={preferred_solver or 'SCIP/CBC'}), "
                f"but native solver execution failed (ORTOOLS_AVAILABLE={ORTOOLS_AVAILABLE}); silent heuristic fallback blocked."
            )

        allocated = {k: 0 for k in avail}

        if not solved_by_ortools:
            blocker_counts = {
                it["asset_id"]: sum(1 for other in scored_items if it["asset_id"] in other["access_blockers"])
                for it in scored_items
            }
            order = sorted(
                range(len(scored_items)),
                key=lambda i: (
                    -blocker_counts[scored_items[i]["asset_id"]],
                    -scored_items[i]["restoration_score"],
                    scored_items[i]["asset_id"],
                ),
            )
            scheduled_ids = set()
            earliest_finish_by_id: Dict[str, int] = {}
            for i in order:
                item = scored_items[i]
                blocker_ids_in_scope = [b_id for b_id in item["access_blockers"] if b_id in id_to_index]
                if any(b_id not in scheduled_ids for b_id in blocker_ids_in_scope):
                    continue
                earliest_start = max((earliest_finish_by_id.get(b_id, 0) for b_id in blocker_ids_in_scope), default=0)
                if earliest_start + item["repair_time_hrs"] > max_shift_hours:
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
                    earliest_finish_by_id[item["asset_id"]] = earliest_start + item["repair_time_hrs"]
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

        # Schedule precedence-respecting start/finish windows and validate makespan <= max_shift_hours
        schedule_windows, makespan_hours = self._schedule_feasible_tasks(
            scored_items, feasible_indices, avail, max_shift_hours
        )
        # Drop any task pushed past shift limit due to cumulative blocker chains
        overflow_indices = {
            i for i in feasible_indices
            if schedule_windows.get(scored_items[i]["asset_id"], (0, max_shift_hours + 1))[1] > max_shift_hours
        }
        if overflow_indices:
            feasible_indices -= overflow_indices
            allocated = {k: 0 for k in avail}
            for i in feasible_indices:
                item = scored_items[i]
                allocated["teams"] += item["required_teams"]
                allocated["techs"] += item["required_techs"]
                allocated["vehicles"] += item["required_vehicles"]
                allocated["heavy"] += item["required_heavy"]
                allocated["pumps"] += item["required_pumps"]
                allocated["generators"] += item["required_generators"]
            schedule_windows, makespan_hours = self._schedule_feasible_tasks(
                scored_items, feasible_indices, avail, max_shift_hours
            )

        scheduled_asset_ids = {scored_items[i]["asset_id"] for i in feasible_indices}
        infeasibility_reasons: List[str] = []

        for i, item in enumerate(scored_items):
            is_feas = i in feasible_indices
            item["is_feasible"] = is_feas
            if is_feas:
                win = schedule_windows.get(item["asset_id"], (0, item["repair_time_hrs"]))
                item["scheduled_start_hr"] = win[0]
                item["scheduled_finish_hr"] = win[1]
                item["blocked_reason"] = None
            else:
                item["scheduled_start_hr"] = None
                item["scheduled_finish_hr"] = None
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

                if i in overflow_indices:
                    reason = f"Precedence schedule exceeded {max_shift_hours}h shift limit"
                elif unmet_blockers:
                    reason = f"Access restricted: Clear {', '.join(unmet_blockers)} first"
                elif missing:
                    reason = f"Resource limit reached: Missing {', '.join(missing)}"
                else:
                    reason = "Resource capacity reached for current operational shift"
                item["blocked_reason"] = reason
                if len(infeasibility_reasons) < 5 and reason not in infeasibility_reasons:
                    infeasibility_reasons.append(reason)

        if scored_items and len(feasible_indices) == 0:
            opt_status = "INFEASIBLE_UNDER_CONSTRAINTS"
            is_optimal = False

        scored_items.sort(key=lambda s: (not s["is_feasible"], s["scheduled_start_hr"] if s["scheduled_start_hr"] is not None else 9999, -s["restoration_score"], s["asset_id"]))
        for rank, item in enumerate(scored_items, start=1):
            item["priority_rank"] = rank

        remaining = {k: max(0, avail[k] - allocated[k]) for k in avail}
        uplift = self._run_closed_loop_uplift(sorted(scheduled_asset_ids))

        return {
            "items": scored_items,
            "allocated": allocated,
            "remaining": remaining,
            "solver_used": solver_used,
            "solver_backend": solver_backend,
            "solver_version": solver_version,
            "is_mathematically_optimal": is_optimal,
            "optimization_status": opt_status,
            "infeasibility_reasons": infeasibility_reasons if opt_status == "INFEASIBLE_UNDER_CONSTRAINTS" else [],
            "makespan_hours": makespan_hours,
            "uplift": uplift,
        }

    def solve_recovery_plan(
        self,
        resources: Optional[Dict[str, int]] = None,
        strategy: str = "bottleneck_cascade",
        force_heuristic: bool = False,
        preferred_solver: Optional[str] = None,
        require_mip: bool = False,
    ) -> Dict[str, Any]:
        """Solves the multi-resource recovery prioritization plan and compares all 4 strategies via closed-loop simulation."""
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

        strict_mip = bool(require_mip or os.getenv("DIGITWIN_REQUIRE_ORTOOLS") == "1")
        if strict_mip and not force_heuristic and not ORTOOLS_AVAILABLE:
            raise RuntimeError(
                "OR-Tools MIP solver is required in strict mode (DIGITWIN_REQUIRE_ORTOOLS=1 / require_mip=True), "
                "but ORTOOLS_AVAILABLE is False."
            )

        candidates = [a for a in self.assets if a.get("status") in ("disrupted", "at_risk", "degraded")]
        avail_clean = {k: max(0, int(resources.get(k, 0))) for k in RESOURCE_KEYS}
        base_res = compute_network_resilience_pct(self.assets)

        if not candidates:
            active_backend = preferred_solver.strip().upper() if preferred_solver else "SCIP/CBC"
            engine_label = (
                f"Google OR-Tools MIP Solver ({active_backend} Branch & Bound — Optimal)"
                if (not force_heuristic and ORTOOLS_AVAILABLE)
                else "DigiTwin Greedy Heuristic Knapsack (Suboptimal / Non-Optimal Fallback)"
            )
            return {
                "total_actions_queued": 0,
                "feasible_actions_count": 0,
                "blocked_actions_count": 0,
                "estimated_total_cost": 0,
                "estimated_total_hours": 0,
                "solver_engine": engine_label,
                "active_strategy": strategy,
                "optimization_status": "NOMINAL_NO_REPAIRS_NEEDED",
                "is_mathematically_optimal": not force_heuristic and ORTOOLS_AVAILABLE,
                "infeasibility_reasons": [],
                "baseline_resilience_pct": base_res,
                "post_repair_resilience_pct": base_res,
                "net_resilience_gain_pct": 0.0,
                "direct_resilience_gain_pct": 0.0,
                "indirect_resilience_gain_pct": 0.0,
                "indirectly_restored_services_count": 0,
                "allocated_resources": {k: 0 for k in avail_clean},
                "remaining_resources": avail_clean,
                "actions": [],
                "strategy_comparisons": self._compute_strategy_comparisons(
                    candidates,
                    resources,
                    force_heuristic=force_heuristic,
                    preferred_solver=preferred_solver,
                    require_mip=strict_mip,
                ),
            }

        primary = self.allocate_for_strategy(
            candidates,
            resources,
            strategy,
            force_heuristic=force_heuristic,
            preferred_solver=preferred_solver,
            require_mip=strict_mip,
        )
        scored_items = primary["items"]
        feasible_items = [item for item in scored_items if item["is_feasible"]]
        feasible_count = len(feasible_items)
        blocked_count = len(scored_items) - feasible_count
        tot_cost = sum(item["repair_cost"] for item in feasible_items)
        uplift = primary["uplift"]

        strategy_comparisons = self._compute_strategy_comparisons(
            candidates,
            resources,
            force_heuristic=force_heuristic,
            preferred_solver=preferred_solver,
            require_mip=strict_mip,
        )

        clean_actions = []
        for item in scored_items:
            action_copy = {k: v for k, v in item.items() if k not in ("criticality", "lost_capacity_pct", "access_blockers")}
            clean_actions.append(action_copy)

        return {
            "total_actions_queued": len(clean_actions),
            "feasible_actions_count": feasible_count,
            "blocked_actions_count": blocked_count,
            "estimated_total_cost": tot_cost,
            "estimated_total_hours": primary["makespan_hours"],
            "solver_engine": primary["solver_used"],
            "active_strategy": strategy,
            "optimization_status": primary["optimization_status"],
            "is_mathematically_optimal": primary["is_mathematically_optimal"],
            "infeasibility_reasons": primary["infeasibility_reasons"],
            "baseline_resilience_pct": uplift["baseline_resilience_pct"],
            "post_repair_resilience_pct": uplift["post_repair_resilience_pct"],
            "net_resilience_gain_pct": uplift["net_resilience_gain_pct"],
            "direct_resilience_gain_pct": uplift["direct_resilience_gain_pct"],
            "indirect_resilience_gain_pct": uplift["indirect_resilience_gain_pct"],
            "indirectly_restored_services_count": uplift["indirectly_restored_services_count"],
            "allocated_resources": primary["allocated"],
            "remaining_resources": primary["remaining"],
            "actions": clean_actions,
            "strategy_comparisons": strategy_comparisons,
        }

    def _compute_strategy_comparisons(
        self,
        candidates: List[Dict[str, Any]],
        resources: Dict[str, int],
        force_heuristic: bool = False,
        preferred_solver: Optional[str] = None,
        require_mip: bool = False,
    ) -> List[Dict[str, Any]]:
        """Evaluates all 4 strategies with full closed-loop post-repair simulation uplift."""
        base_res = compute_network_resilience_pct(self.assets)
        comparisons = []

        for strat_key, strat_label in STRATEGY_LABELS:
            if not candidates:
                comparisons.append({
                    "strategy_id": strat_key,
                    "strategy_name": strat_label,
                    "restored_assets_count": 0,
                    "direct_restored_count": 0,
                    "indirectly_restored_services_count": 0,
                    "baseline_resilience_pct": base_res,
                    "post_repair_resilience_pct": base_res,
                    "net_resilience_gain_pct": 0.0,
                    "direct_resilience_gain_pct": 0.0,
                    "indirect_resilience_gain_pct": 0.0,
                    "projected_resilience_gain": "+0.0%",
                    "estimated_repair_hours": "0 hrs",
                    "estimated_cost_k": "$0k",
                })
                continue

            out = self.allocate_for_strategy(
                candidates,
                resources,
                strat_key,
                force_heuristic=force_heuristic,
                preferred_solver=preferred_solver,
                require_mip=require_mip,
            )
            feasible = [i for i in out["items"] if i["is_feasible"]]
            uplift = out["uplift"]
            est_hrs = out["makespan_hours"]
            est_cost = sum(i["repair_cost"] for i in feasible)

            comparisons.append({
                "strategy_id": strat_key,
                "strategy_name": strat_label,
                "restored_assets_count": len(feasible),
                "direct_restored_count": uplift["direct_restored_count"],
                "indirectly_restored_services_count": uplift["indirectly_restored_services_count"],
                "baseline_resilience_pct": uplift["baseline_resilience_pct"],
                "post_repair_resilience_pct": uplift["post_repair_resilience_pct"],
                "net_resilience_gain_pct": uplift["net_resilience_gain_pct"],
                "direct_resilience_gain_pct": uplift["direct_resilience_gain_pct"],
                "indirect_resilience_gain_pct": uplift["indirect_resilience_gain_pct"],
                "projected_resilience_gain": f"+{uplift['net_resilience_gain_pct']}%",
                "estimated_repair_hours": f"{est_hrs} hrs",
                "estimated_cost_k": f"${est_cost}k",
            })

        return comparisons
