"""
DIGITWIN: Explainable Counterfactual Bottleneck & Marginal Resource Advisor (Phase 4 / Roadmap T4.1)

Provides 100% deterministic mathematical counterfactual attribution (zero black-box ML):
1. Single-Node Leave-One-Out Recovery Uplift: isolates the incremental network-wide resilience
   and downstream service unlock gained by restoring each non-nominal facility individually.
2. Marginal "+1 Resource" Bottleneck Counterfactuals: re-solves RecoveryOptimizer with +1 unit
   per resource vector (or +4h max_shift_hours) to reveal which constraint currently limits recovery.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core.graph_engine import CascadeSimulationEngine
from app.core.optimizer import RESOURCE_KEYS, RecoveryOptimizer, VALID_STRATEGIES


def compute_counterfactual_bottlenecks(
    assets: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    initial_disrupted_ids: List[str],
    time_hour: int = 0,
    manual_fault_ids: Optional[List[str]] = None,
    repaired_ids: Optional[List[str]] = None,
    hazard_exposure: Optional[Dict[str, Any]] = None,
    resources: Optional[Dict[str, int]] = None,
    strategy: str = "bottleneck_cascade",
    preferred_solver: Optional[str] = None,
) -> Dict[str, Any]:
    """Computes verifiable node-level counterfactual fragility & +1 marginal resource unlocks."""
    if strategy not in VALID_STRATEGIES:
        raise ValueError(f"Invalid recovery strategy '{strategy}'. Supported: {sorted(VALID_STRATEGIES)}")

    res_cfg = {
        "teams": 6,
        "techs": 12,
        "vehicles": 8,
        "heavy": 3,
        "pumps": 4,
        "generators": 4,
        "max_shift_hours": 24,
    }
    if resources:
        for k, v in resources.items():
            if k in res_cfg:
                res_cfg[k] = max(1 if k == "max_shift_hours" else 0, int(v))

    engine = CascadeSimulationEngine(assets, edges)
    base_sim = engine.run_simulation(
        initial_disrupted_ids=initial_disrupted_ids,
        time_hour=time_hour,
        manual_fault_ids=manual_fault_ids,
        repaired_ids=repaired_ids,
        hazard_exposure=hazard_exposure,
    )
    base_res = float(base_sim["resilience_score"])
    base_assets_by_id = {a["id"]: a for a in base_sim["assets"]}
    prior_rep = set(repaired_ids or ())

    # 1. Single-node counterfactual recovery attribution (disrupted + at_risk + degraded nodes)
    candidates = [
        a for a in base_sim["assets"]
        if a.get("status") in ("disrupted", "at_risk", "degraded")
    ]
    node_attribution: List[Dict[str, Any]] = []
    for cand in sorted(candidates, key=lambda x: x["id"]):
        aid = cand["id"]
        cf_engine = CascadeSimulationEngine(assets, edges)
        cf_sim = cf_engine.run_simulation(
            initial_disrupted_ids=initial_disrupted_ids,
            time_hour=time_hour,
            manual_fault_ids=manual_fault_ids,
            repaired_ids=sorted(prior_rep | {aid}),
            hazard_exposure=hazard_exposure,
        )
        cf_res = float(cf_sim["resilience_score"])
        uplift = round(cf_res - base_res, 1)
        unlocked = sorted(
            a["id"] for a in cf_sim["assets"]
            if a["id"] != aid and float(a.get("operational_capacity", 0.0)) > float(base_assets_by_id[a["id"]].get("operational_capacity", 0.0)) + 0.05
        )
        node_attribution.append({
            "asset_id": aid,
            "asset_name": cand.get("name", aid),
            "sector": cand.get("sector", "GEN"),
            "current_status": cand.get("status"),
            "counterfactual_resilience_pct": cf_res,
            "single_node_resilience_uplift_pct": uplift,
            "unlocked_downstream_count": len(unlocked),
            "unlocked_downstream_ids": unlocked[:10],
        })

    node_attribution.sort(
        key=lambda x: (-x["single_node_resilience_uplift_pct"], -x["unlocked_downstream_count"], x["asset_id"])
    )
    for rank, item in enumerate(node_attribution, start=1):
        item["fragility_rank"] = rank

    # 2. Marginal +1 resource / +4h shift-horizon counterfactuals against actual RecoveryOptimizer
    sim_ctx = {
        "initial_disrupted_ids": list(initial_disrupted_ids),
        "time_hour": time_hour,
        "manual_fault_ids": list(manual_fault_ids or ()),
        "repaired_ids": sorted(prior_rep),
        "hazard_exposure": hazard_exposure,
    }
    base_opt = RecoveryOptimizer(base_sim["assets"], engine, simulation_context=sim_ctx)
    base_plan = base_opt.solve_recovery_plan(resources=res_cfg, strategy=strategy, preferred_solver=preferred_solver)
    base_post_res = float(base_plan["post_repair_resilience_pct"])
    base_sel = {a["asset_id"] for a in base_plan["actions"] if a["is_feasible"]}

    increments: List[tuple] = [(k, 1, f"+1 {k}") for k in RESOURCE_KEYS] + [("max_shift_hours", 4, "+4h shift window")]
    resource_counterfactuals: List[Dict[str, Any]] = []
    for key, delta, label in increments:
        test_res = dict(res_cfg)
        test_res[key] = test_res[key] + delta
        cf_opt = RecoveryOptimizer(base_sim["assets"], engine, simulation_context=sim_ctx)
        cf_plan = cf_opt.solve_recovery_plan(resources=test_res, strategy=strategy, preferred_solver=preferred_solver)
        cf_sel = {a["asset_id"] for a in cf_plan["actions"] if a["is_feasible"]}
        new_assets = sorted(cf_sel - base_sel)
        marginal_gain = round(float(cf_plan["post_repair_resilience_pct"]) - base_post_res, 1)
        resource_counterfactuals.append({
            "resource_key": key,
            "increment": delta,
            "label": label,
            "base_limit": res_cfg[key],
            "counterfactual_limit": test_res[key],
            "baseline_post_repair_resilience_pct": base_post_res,
            "counterfactual_post_repair_resilience_pct": float(cf_plan["post_repair_resilience_pct"]),
            "marginal_net_resilience_gain_pct": marginal_gain,
            "newly_unlocked_asset_ids": new_assets,
            "additional_feasible_actions": max(0, len(cf_sel) - len(base_sel)),
            "is_binding_bottleneck": marginal_gain > 0.0 or len(new_assets) > 0,
        })

    resource_counterfactuals.sort(
        key=lambda x: (-x["marginal_net_resilience_gain_pct"], -x["additional_feasible_actions"], x["resource_key"])
    )

    return {
        "strategy": strategy,
        "baseline_resilience_pct": base_res,
        "baseline_post_repair_resilience_pct": base_post_res,
        "baseline_feasible_actions_count": len(base_sel),
        "solver_engine": base_plan["solver_engine"],
        "top_node_bottlenecks": node_attribution[:10],
        "marginal_resource_counterfactuals": resource_counterfactuals,
        "methodology_note": (
            "EXPLAINABLE MATHEMATICAL ATTRIBUTION ONLY (Zero ML/AI weights): Every uplift figure "
            "is reproduced directly by counterfactual graph/optimizer re-execution."
        ),
    }
