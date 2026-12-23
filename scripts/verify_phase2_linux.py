#!/usr/bin/env python3
"""
DIGITWIN Phase 2 (M2.1 + M2.2 + M2.3) Independent Linux Verification Script.

Verifies:
1. OR-Tools SCIP and CBC native availability, exact SolverVersion(), and non-trivial knapsack optimality.
2. Strict MIP execution (refusing silent fallback to heuristic) across SCIP, CBC, and Heuristic on identical scenarios.
3. Access precedence scheduling (trn-3 -> pwr-1), shift limits, infeasible/zero-repair states, and closed-loop resilience accounting.
4. Live PostgreSQL/PostGIS ST_Intersects, ST_Distance::geography, and ST_PointOnSurface parity with Python spatial engine.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.graph_engine import CascadeSimulationEngine
from app.core.optimizer import ORTOOLS_AVAILABLE, RecoveryOptimizer, pywraplp
from app.core.sensitivity import PARAMETER_UNCERTAINTY_REGISTER, run_bounded_sensitivity_analysis
from app.core.spatial_hazard import (
    DEFAULT_CYCLONE_PARAMS,
    DEFAULT_FLOOD_ZONES,
    haversine_distance_m,
    point_intersects_geojson,
    postgis_evaluate_polygon_intersections,
    postgis_evaluate_radial_distances_m,
    resolve_spatial_hazard_exposure,
)
from app.seed_data import SEED_ASSETS, SEED_EDGES


def _region_graph(region: str):
    nodes = [dict(a) for a in SEED_ASSETS if a["region"] == region]
    ids = {a["id"] for a in nodes}
    edges = [dict(e) for e in SEED_EDGES if e["from_asset_id"] in ids and e["to_asset_id"] in ids]
    return nodes, edges


def verify_solvers() -> dict:
    assert ORTOOLS_AVAILABLE and pywraplp is not None, "OR-Tools failed to import or load native shared libraries"
    ortools_ver = importlib.metadata.version("ortools")

    knapsack_results = {}
    for backend in ("SCIP", "CBC"):
        solver = pywraplp.Solver.CreateSolver(backend)
        assert solver is not None, f"OR-Tools solver backend '{backend}' is unavailable"
        ver = solver.SolverVersion()
        # Knapsack trap where value/weight greedy picks x0 (61) instead of optimal x1+x2 (100)
        x0 = solver.BoolVar("x0")
        x1 = solver.BoolVar("x1")
        x2 = solver.BoolVar("x2")
        solver.Add(6 * x0 + 5 * x1 + 5 * x2 <= 10)
        solver.Maximize(61 * x0 + 50 * x1 + 50 * x2)
        status = solver.Solve()
        assert status == pywraplp.Solver.OPTIMAL, f"{backend} knapsack did not reach OPTIMAL (status={status})"
        obj = round(solver.Objective().Value(), 6)
        assert obj == 100.0, f"{backend} knapsack expected optimal objective 100.0, got {obj}"
        assert x0.solution_value() < 0.5 and x1.solution_value() > 0.5 and x2.solution_value() > 0.5
        knapsack_results[backend] = {
            "solver_version": ver,
            "status": "OPTIMAL",
            "objective": obj,
            "selected": [0, 1, 1],
        }

    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "ortools_package_version": ortools_ver,
        "solvers": knapsack_results,
    }


def verify_optimizer_scenarios() -> dict:
    default_res = {"teams": 6, "techs": 12, "vehicles": 8, "heavy": 3, "pumps": 4, "generators": 4, "max_shift_hours": 24}
    tight_res = {"teams": 2, "techs": 6, "vehicles": 4, "heavy": 2, "pumps": 2, "generators": 2, "max_shift_hours": 12}
    constrained_2t = {"teams": 2, "techs": 4, "vehicles": 3, "heavy": 2, "pumps": 2, "generators": 2, "max_shift_hours": 24}

    matrix = [
        ("bhm_flood_default", "bhimavaram", "flood", "cat4", 12.0, 0, "bottleneck_cascade", default_res),
        ("bhm_cyc12_default", "bhimavaram", "cyclone", "cat4", 12.0, 0, "bottleneck_cascade", default_res),
        ("bhm_cyc20_default", "bhimavaram", "cyclone", "cat4", 20.0, 0, "bottleneck_cascade", default_res),
        ("bhm_cyc20_tight12h", "bhimavaram", "cyclone", "cat4", 20.0, 0, "bottleneck_cascade", tight_res),
        ("bhm_cyc20_2teams", "bhimavaram", "cyclone", "cat4", 20.0, 0, "bottleneck_cascade", constrained_2t),
        ("pk_flood_default", "palakollu", "flood", "cat4", 12.0, 0, "life_safety", default_res),
    ]

    comparisons = []
    for label, region, scen, sev, surge, hour, strat, res_cfg in matrix:
        assets, edges = _region_graph(region)
        exp = resolve_spatial_hazard_exposure(scen, assets, region=region, cyclone_severity=sev, surge_radius_km=surge)
        eng = CascadeSimulationEngine(assets, edges)
        sim = eng.run_simulation(exp["shock_ids"], time_hour=hour, hazard_exposure=exp)
        opt = RecoveryOptimizer(sim["assets"], eng, simulation_context=eng.last_run_params)

        scip_plan = opt.solve_recovery_plan(resources=res_cfg, strategy=strat, preferred_solver="SCIP", require_mip=True)
        cbc_plan = opt.solve_recovery_plan(resources=res_cfg, strategy=strat, preferred_solver="CBC", require_mip=True)
        heur_plan = opt.solve_recovery_plan(resources=res_cfg, strategy=strat, force_heuristic=True)

        for tag, plan in (("SCIP", scip_plan), ("CBC", cbc_plan)):
            assert plan["is_mathematically_optimal"] is True, f"{label}/{tag} failed optimality"
            assert plan["optimization_status"] == "OPTIMAL", f"{label}/{tag} status={plan['optimization_status']}"
            assert f"({tag} Branch & Bound" in plan["solver_engine"], plan["solver_engine"]

        assert heur_plan["is_mathematically_optimal"] is False
        assert "Suboptimal" in heur_plan["solver_engine"]

        scip_obj = round(sum(a["restoration_score"] for a in scip_plan["actions"] if a["is_feasible"]), 3)
        cbc_obj = round(sum(a["restoration_score"] for a in cbc_plan["actions"] if a["is_feasible"]), 3)
        heur_obj = round(sum(a["restoration_score"] for a in heur_plan["actions"] if a["is_feasible"]), 3)

        assert abs(scip_obj - cbc_obj) <= 1e-6, f"{label}: SCIP obj {scip_obj} != CBC obj {cbc_obj}"
        assert scip_obj >= heur_obj - 1e-6, f"{label}: MIP obj {scip_obj} < Heuristic obj {heur_obj}"

        # Verify closed-loop uplift and resource caps on BOTH SCIP and CBC
        for tag, plan in (("SCIP", scip_plan), ("CBC", cbc_plan), ("HEURISTIC", heur_plan)):
            feas_ids = [a["asset_id"] for a in plan["actions"] if a["is_feasible"]]
            indep = CascadeSimulationEngine(assets, edges).run_simulation(
                exp["shock_ids"], time_hour=hour, repaired_ids=feas_ids, hazard_exposure=exp
            )
            assert plan["post_repair_resilience_pct"] == indep["resilience_score"], (label, tag)
            assert abs((plan["direct_resilience_gain_pct"] + plan["indirect_resilience_gain_pct"]) - plan["net_resilience_gain_pct"]) <= 0.15
            for r_k in ("teams", "techs", "vehicles", "heavy", "pumps", "generators"):
                assert plan["allocated_resources"][r_k] <= res_cfg[r_k]

        if label == "bhm_cyc20_default":
            by_scip = {a["asset_id"]: a for a in scip_plan["actions"]}
            assert by_scip["trn-3"]["is_feasible"] and by_scip["pwr-1"]["is_feasible"]
            assert by_scip["pwr-1"]["scheduled_start_hr"] >= by_scip["trn-3"]["scheduled_finish_hr"]
            assert by_scip["pwr-1"]["scheduled_finish_hr"] == 14
            assert scip_plan["estimated_total_hours"] >= 14

        comparisons.append({
            "case": label,
            "baseline_res_pct": scip_plan["baseline_resilience_pct"],
            "scip_obj": scip_obj,
            "cbc_obj": cbc_obj,
            "heur_obj": heur_obj,
            "scip_net_gain_pct": scip_plan["net_resilience_gain_pct"],
            "scip_direct_indirect": [scip_plan["direct_resilience_gain_pct"], scip_plan["indirect_resilience_gain_pct"]],
            "heur_net_gain_pct": heur_plan["net_resilience_gain_pct"],
            "scip_makespan_hr": scip_plan["estimated_total_hours"],
            "heur_makespan_hr": heur_plan["estimated_total_hours"],
        })

    # Synthetic knapsack superiority proof: MED (crit=5, teams=2, score=75) vs TEL-A+TEL-B (crit=4, teams=1 each, score=60+60=120)
    syn_assets = [
        {"id": "M_TRAP", "name": "General Hospital", "sector": "MED", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 5, "backup_cap_hours": 0, "repair_time_hrs": 4, "repair_cost": 40},
        {"id": "T_A", "name": "Relay Alpha", "sector": "TEL", "lat": 16.51, "lng": 81.51, "region": "syn", "criticality": 4, "backup_cap_hours": 0, "repair_time_hrs": 4, "repair_cost": 20},
        {"id": "T_B", "name": "Relay Beta", "sector": "TEL", "lat": 16.52, "lng": 81.52, "region": "syn", "criticality": 4, "backup_cap_hours": 0, "repair_time_hrs": 4, "repair_cost": 20},
    ]
    syn_eng = CascadeSimulationEngine(syn_assets, [])
    syn_sim = syn_eng.run_simulation(["M_TRAP", "T_A", "T_B"], time_hour=0)
    syn_opt = RecoveryOptimizer(syn_sim["assets"], syn_eng, simulation_context=syn_eng.last_run_params)
    syn_res = {"teams": 2, "techs": 10, "vehicles": 10, "heavy": 10, "pumps": 10, "generators": 10, "max_shift_hours": 24}
    syn_scip = syn_opt.solve_recovery_plan(resources=syn_res, strategy="bottleneck_cascade", preferred_solver="SCIP", require_mip=True)
    syn_cbc = syn_opt.solve_recovery_plan(resources=syn_res, strategy="bottleneck_cascade", preferred_solver="CBC", require_mip=True)
    syn_heur = syn_opt.solve_recovery_plan(resources=syn_res, strategy="bottleneck_cascade", force_heuristic=True)
    syn_scip_ids = sorted(a["asset_id"] for a in syn_scip["actions"] if a["is_feasible"])
    syn_cbc_ids = sorted(a["asset_id"] for a in syn_cbc["actions"] if a["is_feasible"])
    syn_heur_ids = sorted(a["asset_id"] for a in syn_heur["actions"] if a["is_feasible"])
    assert syn_scip_ids == ["T_A", "T_B"] and syn_cbc_ids == ["T_A", "T_B"], (syn_scip_ids, syn_cbc_ids)
    assert syn_heur_ids == ["M_TRAP"], syn_heur_ids
    comparisons.append({
        "case": "synthetic_knapsack_trap",
        "baseline_res_pct": syn_scip["baseline_resilience_pct"],
        "scip_obj": round(sum(a["restoration_score"] for a in syn_scip["actions"] if a["is_feasible"]), 3),
        "cbc_obj": round(sum(a["restoration_score"] for a in syn_cbc["actions"] if a["is_feasible"]), 3),
        "heur_obj": round(sum(a["restoration_score"] for a in syn_heur["actions"] if a["is_feasible"]), 3),
        "scip_net_gain_pct": syn_scip["net_resilience_gain_pct"],
        "scip_direct_indirect": [syn_scip["direct_resilience_gain_pct"], syn_scip["indirect_resilience_gain_pct"]],
        "heur_net_gain_pct": syn_heur["net_resilience_gain_pct"],
        "scip_makespan_hr": syn_scip["estimated_total_hours"],
        "heur_makespan_hr": syn_heur["estimated_total_hours"],
    })

    # Edge cases: zero-team infeasible, short-shift infeasible, zero-repair nominal
    bhm_a, bhm_e = _region_graph("bhimavaram")
    exp_f = resolve_spatial_hazard_exposure("flood", bhm_a, region="bhimavaram")
    eng_f = CascadeSimulationEngine(bhm_a, bhm_e)
    sim_f = eng_f.run_simulation(exp_f["shock_ids"], time_hour=0, hazard_exposure=exp_f)
    opt_f = RecoveryOptimizer(sim_f["assets"], eng_f)
    for bad_res in (
        {"teams": 6, "techs": 12, "vehicles": 8, "heavy": 3, "pumps": 4, "generators": 4, "max_shift_hours": 1},
        {"teams": 0, "techs": 0, "vehicles": 0, "heavy": 0, "pumps": 0, "generators": 0, "max_shift_hours": 24},
    ):
        for b in ("SCIP", "CBC"):
            inf_p = opt_f.solve_recovery_plan(resources=bad_res, preferred_solver=b, require_mip=True)
            assert inf_p["optimization_status"] == "INFEASIBLE_UNDER_CONSTRAINTS"
            assert inf_p["is_mathematically_optimal"] is False
            assert inf_p["feasible_actions_count"] == 0

    nom_eng = CascadeSimulationEngine(bhm_a, bhm_e)
    nom_sim = nom_eng.run_simulation([], time_hour=0)
    nom_p = RecoveryOptimizer(nom_sim["assets"], nom_eng).solve_recovery_plan(preferred_solver="SCIP", require_mip=True)
    assert nom_p["optimization_status"] == "NOMINAL_NO_REPAIRS_NEEDED"

    # Negative check: request nonexistent MIP solver with require_mip=True -> MUST fail loudly
    raised = False
    try:
        opt_f.solve_recovery_plan(preferred_solver="NONEXISTENT_SOLVER", require_mip=True)
    except RuntimeError:
        raised = True
    assert raised, "require_mip=True did not raise RuntimeError when solver failed to instantiate!"

    return {"comparisons": comparisons, "edge_cases_passed": True, "strict_no_silent_fallback_verified": True}


def verify_postgis_phase2(require_postgis: bool) -> dict:
    pg_url = os.getenv("TEST_POSTGIS_URL") or (os.getenv("DATABASE_URL", "") if os.getenv("DATABASE_URL", "").startswith("postgresql") else "")
    if not pg_url:
        if require_postgis:
            raise RuntimeError("PostGIS live URL missing (TEST_POSTGIS_URL / DATABASE_URL)")
        return {"skipped": True, "reason": "No PostgreSQL/PostGIS URL configured"}

    import psycopg
    from psycopg.rows import dict_row
    from app.database import UnifiedConnection

    raw = psycopg.connect(pg_url, row_factory=dict_row, connect_timeout=5)
    try:
        uconn = UnifiedConnection(raw, is_pg=True)
        ver_row = uconn.execute("SELECT PostGIS_Lib_Version() AS pgis_ver").fetchone()
        all_bhm = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
        fgeom = DEFAULT_FLOOD_ZONES["bhimavaram"]["geometry"]
        c_def = DEFAULT_CYCLONE_PARAMS["bhimavaram"]

        pg_poly_hits = postgis_evaluate_polygon_intersections(uconn, all_bhm, fgeom)
        py_poly_hits = {a["id"]: point_intersects_geojson(a["lat"], a["lng"], fgeom) for a in all_bhm}
        assert pg_poly_hits == py_poly_hits, f"PostGIS ST_Intersects != Python ray-casting: {pg_poly_hits} vs {py_poly_hits}"

        pg_dists = postgis_evaluate_radial_distances_m(uconn, all_bhm, c_def["center_lat"], c_def["center_lng"])
        max_delta_m = 0.0
        for a in all_bhm:
            py_d = haversine_distance_m(c_def["center_lat"], c_def["center_lng"], a["lat"], a["lng"])
            pg_d = pg_dists[a["id"]]
            delta = abs(pg_d - py_d)
            max_delta_m = max(max_delta_m, delta)
            # PostGIS ::geography uses WGS84 ellipsoid vs 6371km sphere (~0.25-0.5% meridional variance)
            allowed_delta_m = max(25.0, 0.006 * pg_d)
            assert delta <= allowed_delta_m, f"Distance delta too high for {a['id']}: {delta}m > {allowed_delta_m}m"
            for r_m in (8000.0, 12000.0, 20000.0):
                assert (pg_d <= r_m) == (py_d <= r_m), f"Cyclone boundary classification flip at {r_m}m for {a['id']}"

        # Verify ST_PointOnSurface sits strictly inside concave polygon
        c_poly = json.dumps({
            "type": "Polygon",
            "coordinates": [[
                [81.40, 16.40], [81.55, 16.40], [81.55, 16.43], [81.43, 16.43],
                [81.43, 16.57], [81.55, 16.57], [81.55, 16.60], [81.40, 16.60], [81.40, 16.40],
            ]],
        })
        pt_row = uconn.execute(
            "SELECT ST_IsValid(g) AS valid, ST_Contains(g, ST_PointOnSurface(g)) AS pos_inside "
            "FROM (SELECT ST_SetSRID(ST_GeomFromGeoJSON(?), 4326) AS g) s",
            (c_poly,),
        ).fetchone()
        assert pt_row["valid"] is True and pt_row["pos_inside"] is True

        # Verify M2.5 PostGIS ST_DWithin proximity helper SQL contract on live PostGIS database
        from app.core.gis_workspace import _infer_proximity_edges_postgis

        mock_nodes = [
            {"id": a["id"], "sector": a["sector"], "lat": a["lat"], "lng": a["lng"]}
            for a in all_bhm[:4]
        ]
        # Verify query compiles & executes cleanly against live PostGIS schema even if 0 rows match non-existent dataset ID
        prox_empty = _infer_proximity_edges_postgis(uconn, ["__nonexistent_ds__"], mock_nodes, 5.0)
        assert prox_empty == []

        return {
            "postgis_lib_version": ver_row["pgis_ver"],
            "bhimavaram_flood_polygon_hits": sorted(k for k, v in pg_poly_hits.items() if v),
            "max_cyclone_geodesic_vs_haversine_delta_m": round(max_delta_m, 3),
            "st_point_on_surface_concave_inside": True,
            "st_dwithin_workspace_query_verified": True,
        }
    finally:
        raw.close()


def verify_sensitivity_m24() -> dict:
    """M2.4: Executes bounded sensitivity sweeps end-to-end under live SCIP and CBC MIP solvers."""
    bhm_a, bhm_e = _region_graph("bhimavaram")

    # 1. Zero-uncertainty identity under live SCIP and CBC
    for backend in ("SCIP", "CBC"):
        zero_out = run_bounded_sensitivity_analysis(
            bhm_a,
            bhm_e,
            scenario_id="flood",
            region="bhimavaram",
            time_hour=4,
            lower_pct=0.0,
            upper_pct=0.0,
            steps_per_parameter=2,
            preferred_solver=backend,
        )
        env = zero_out["envelope"]
        assert env["min_resilience_pct"] == env["baseline_resilience_pct"] == env["max_resilience_pct"], (backend, env)
        assert env["resilience_span_pct"] == 0.0
        assert env["min_makespan_hrs"] == env["baseline_makespan_hrs"] == env["max_makespan_hrs"]

    # 2. Full ±20% OAT sweeps under both SCIP and CBC -> identical resilience & makespan envelopes
    scip_cyc = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="cyclone", region="bhimavaram", time_hour=6, surge_radius_km=12.0,
        lower_pct=-20.0, upper_pct=20.0, preferred_solver="SCIP",
    )
    cbc_cyc = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="cyclone", region="bhimavaram", time_hour=6, surge_radius_km=12.0,
        lower_pct=-20.0, upper_pct=20.0, preferred_solver="CBC",
    )
    assert scip_cyc["envelope"] == cbc_cyc["envelope"], f"SCIP vs CBC sensitivity envelope mismatch: {scip_cyc['envelope']} vs {cbc_cyc['envelope']}"

    # 3. Deterministic seeded joint exploration under live SCIP + constrained infeasibility under CBC
    seed1 = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="flood", region="bhimavaram", time_hour=4,
        lower_pct=-20.0, upper_pct=20.0, ensemble_samples=6, random_seed=42, preferred_solver="SCIP",
    )
    seed2 = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="flood", region="bhimavaram", time_hour=4,
        lower_pct=-20.0, upper_pct=20.0, ensemble_samples=6, random_seed=42, preferred_solver="SCIP",
    )
    assert seed1["envelope"] == seed2["envelope"]
    assert seed1["parameter_impacts"] == seed2["parameter_impacts"]
    assert seed1["total_scenarios_evaluated"] == 25

    tight_res = {"teams": 1, "techs": 3, "vehicles": 2, "heavy": 1, "pumps": 1, "generators": 1, "max_shift_hours": 10}
    infeas = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="flood", region="bhimavaram", resources=tight_res,
        selected_parameters=["repair_resources", "repair_duration"], lower_pct=-60.0, upper_pct=20.0, preferred_solver="CBC",
    )
    assert infeas["envelope"]["infeasible_scenarios_count"] >= 1
    assert len(infeas["recommendation_robustness"]["always_critical_assets"]) >= 1

    return {
        "register_count": len(PARAMETER_UNCERTAINTY_REGISTER),
        "cyclone_cat4_12km_T6h_scip_cbc_envelope": scip_cyc["envelope"],
        "cyclone_top3_drivers": [
            {
                "rank": p["impact_rank"],
                "parameter": p["parameter"],
                "swing_pts": p["absolute_resilience_swing_pct"],
            }
            for p in scip_cyc["parameter_impacts"][:3]
        ],
        "flood_T4h_seeded25_envelope": seed1["envelope"],
        "flood_T4h_seeded25_ms": seed1["compute_time_ms"],
        "tight_resources_infeasible_count": infeas["envelope"]["infeasible_scenarios_count"],
        "scip_cbc_envelope_parity": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="DIGITWIN Phase 2 Linux Scientific & Solver Verifier")
    parser.add_argument("--require-postgis", action="store_true", help="Fail if live PostGIS URL is absent")
    args = parser.parse_args()

    report = {
        "env_and_solvers": verify_solvers(),
        "optimizer_benchmarks": verify_optimizer_scenarios(),
        "sensitivity_m24_mip": verify_sensitivity_m24(),
        "postgis_spatial": verify_postgis_phase2(args.require_postgis),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
