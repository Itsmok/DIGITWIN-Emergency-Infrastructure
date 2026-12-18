"""
DIGITWIN: Bounded Parameter Sensitivity & Uncertainty Analysis Engine (Phase 2 M2.4)

Quantifies how bounded perturbations across uncertain infrastructure, hazard,
and operational parameters propagate end-to-end through:
  1. Spatial hazard exposure (flood polygon scale / cyclone surge radius)
  2. Double-buffered cascading failure propagation (edge weights, backup duration & floor, asset criticality)
  3. Recovery prioritization and scheduling (repair durations, costs, resource requirements/availability)

Scientific & Statistical Boundaries:
- Parameter ranges (e.g., default -20% to +20%) represent BOUNDED EXPLORATORY SENSITIVITY SWEEPS,
  NOT empirically measured probability distributions or statistical confidence intervals.
- Random multi-parameter exploration (when ensemble_samples > 0) draws bounded uniform samples
  over [lower_pct, upper_pct] using an explicit integer seed for deterministic reproducibility.
- Parameters whose physical relationships require uncollected field data (e.g., flood depth-damage curves,
  plinth heights, wind-gust fragility) are registered explicitly under 'unknown' provenance.
"""

from __future__ import annotations

from copy import deepcopy
import math
import random
import time
from typing import Any, Dict, List, Optional, Tuple

from app.core.graph_engine import CascadeModelConfig, CascadeSimulationEngine
from app.core.optimizer import RESOURCE_KEYS, RecoveryOptimizer, VALID_STRATEGIES
from app.core.spatial_hazard import (
    DEFAULT_CYCLONE_PARAMS,
    DEFAULT_FLOOD_ZONES,
    representative_point_on_surface,
    resolve_spatial_hazard_exposure,
    validate_geojson_geometry,
)

MAX_ALLOWED_SCENARIOS = 80
DEFAULT_BOUND_LOWER_PCT = -20.0
DEFAULT_BOUND_UPPER_PCT = 20.0

# M2.4.1 Parameter Uncertainty Register: separates provenance categories transparently.
PARAMETER_UNCERTAINTY_REGISTER: Dict[str, Dict[str, Any]] = {
    "asset_criticality": {
        "parameter": "asset_criticality",
        "label": "Asset Criticality Weights (1–5)",
        "category": "infrastructure_weighting",
        "provenance": "synthetic_assumption",
        "domain_min": 1,
        "domain_max": 5,
        "value_type": "int",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "APSDMA / Line Departments (district survey needed)",
        "model_effect": "Weights network resilience index R(t) and optimizer scoring S_i.",
    },
    "edge_weight": {
        "parameter": "edge_weight",
        "label": "Dependency Edge Strength (w_e)",
        "category": "dependency_topology",
        "provenance": "synthetic_assumption",
        "domain_min": 0.1,
        "domain_max": 1.0,
        "value_type": "float",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "APTRANSCO / RWS&S / DoT utility engineers",
        "model_effect": "Controls single-feed loss attenuation 1 - w_e*(1-a_u) and redundant ceiling.",
    },
    "backup_duration": {
        "parameter": "backup_duration",
        "label": "Emergency Backup Duration (hours)",
        "category": "reserve_endurance",
        "provenance": "synthetic_assumption",
        "domain_min": 0,
        "domain_max": 72,
        "value_type": "int",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "Hospital / Substation / Pumping Station facility logs",
        "model_effect": "Determines reserve depletion cliff when T+hour > backup_cap_hours.",
    },
    "backup_capacity_floor": {
        "parameter": "backup_capacity_floor",
        "label": "Reserve Capacity Floor (fraction)",
        "category": "reserve_endurance",
        "provenance": "synthetic_assumption",
        "domain_min": 0.05,
        "domain_max": 0.95,
        "value_type": "float",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "APTRANSCO / Medical Engineering",
        "model_effect": "Baseline emergency generator/battery supply fraction while fuel lasts.",
    },
    "repair_duration": {
        "parameter": "repair_duration",
        "label": "Estimated Repair Duration (hours)",
        "category": "recovery_operations",
        "provenance": "synthetic_assumption",
        "domain_min": 1,
        "domain_max": 72,
        "value_type": "int",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "APSDMA / Engineering Repair Battalions",
        "model_effect": "Alters makespan, shift-horizon feasibility, and rapid-feasibility ranking.",
    },
    "repair_resources": {
        "parameter": "repair_resources",
        "label": "Available Repair Fleet & Crew Pool",
        "category": "recovery_operations",
        "provenance": "observed_or_external",
        "domain_min": 0,
        "domain_max": 200,
        "value_type": "int",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "District Emergency Operations Centre (DEOC) dispatch roster",
        "model_effect": "Scales available teams, technicians, vehicles, heavy gear, pumps & generators (uses caller DEOC roster when provided; default [6,12,8,3,4,4] is synthetic).",
    },
    "repair_cost": {
        "parameter": "repair_cost",
        "label": "Estimated Repair Cost ($k proxy)",
        "category": "recovery_operations",
        "provenance": "synthetic_assumption",
        "domain_min": 1,
        "domain_max": 10000,
        "value_type": "int",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "Departmental Schedule of Rates",
        "model_effect": "Affects cost_efficiency_ratio and rapid_feasibility priority scores.",
    },
    "cyclone_surge_radius": {
        "parameter": "cyclone_surge_radius",
        "label": "Cyclone Radial Reach (km)",
        "category": "hazard_exposure",
        "provenance": "synthetic_assumption",
        "domain_min": 0.5,
        "domain_max": 100.0,
        "value_type": "float",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "IMD / INCOIS cyclone track & surge advisories",
        "model_effect": "Expands or contracts geodesic radial shock footprint (Haversine / PostGIS).",
    },
    "flood_zone_scale": {
        "parameter": "flood_zone_scale",
        "label": "Flood Polygon Boundary Scale (x)",
        "category": "hazard_exposure",
        "provenance": "synthetic_assumption",
        "domain_min": 0.5,
        "domain_max": 2.0,
        "value_type": "float",
        "sweepable": True,
        "default_lower_pct": -20.0,
        "default_upper_pct": 20.0,
        "data_owner": "CWC / APSDMA flood inundation polygons",
        "model_effect": "Scales flood zone geometry around interior point (ST_PointOnSurface) for boundary uncertainty.",
    },
    # Non-sweepable unknown physical parameters documented transparently (M2.4.1)
    "flood_depth_fragility_curves": {
        "parameter": "flood_depth_fragility_curves",
        "label": "Inundation Depth (m) vs. Structural Damage Curves",
        "category": "physical_fragility",
        "provenance": "unknown",
        "domain_min": None,
        "domain_max": None,
        "value_type": "unmodeled",
        "sweepable": False,
        "default_lower_pct": 0.0,
        "default_upper_pct": 0.0,
        "data_owner": "CWC / Survey of India DEM / Engineering Plinth Audit",
        "model_effect": "Currently bypassed via binary polygon exposure; requires asset plinth heights & depth curves.",
    },
    "wind_gust_fragility_thresholds": {
        "parameter": "wind_gust_fragility_thresholds",
        "label": "Peak Wind Gust (km/h) Tower/Pole Failure Curves",
        "category": "physical_fragility",
        "provenance": "unknown",
        "domain_min": None,
        "domain_max": None,
        "value_type": "unmodeled",
        "sweepable": False,
        "default_lower_pct": 0.0,
        "default_upper_pct": 0.0,
        "data_owner": "IMD / DoT / APTRANSCO structural design standards",
        "model_effect": "Currently bypassed via radial distance tiers; wind-shear fragility uncalibrated.",
    },
    "inter_asset_travel_time_matrix": {
        "parameter": "inter_asset_travel_time_matrix",
        "label": "Road-Network Crew Travel Impedance (hours)",
        "category": "recovery_operations",
        "provenance": "unknown",
        "domain_min": None,
        "domain_max": None,
        "value_type": "unmodeled",
        "sweepable": False,
        "default_lower_pct": 0.0,
        "default_upper_pct": 0.0,
        "data_owner": "AP R&B Road Centerline & Bridge Clearance GIS",
        "model_effect": "Scheduler models binary access blockers & shift pool release, not point-to-point drive times.",
    },
}

DEFAULT_SWEEP_PARAMETERS: Tuple[str, ...] = tuple(
    k for k, v in PARAMETER_UNCERTAINTY_REGISTER.items() if v["sweepable"]
)


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _scale_geojson_geometry(geom: Dict[str, Any], scale_factor: float) -> Dict[str, Any]:
    """
    Uniformly scales a WGS84 Polygon, MultiPolygon, Feature, or FeatureCollection
    about each component polygon's interior ST_PointOnSurface equivalent while preserving
    ring order, holes, coordinate order, and ring closure.
    """
    if not geom or abs(scale_factor - 1.0) <= 1e-9:
        return deepcopy(geom)

    def _scale_single_polygon_rings(rings: List[List[List[float]]]) -> List[List[List[float]]]:
        clat, clng, _ = representative_point_on_surface({"type": "Polygon", "coordinates": rings})
        if clat is None or clng is None:
            return deepcopy(rings)
        scaled_rings: List[List[List[float]]] = []
        for ring in rings:
            out: List[List[float]] = []
            for pt in ring:
                lng = _clamp(clng + scale_factor * (float(pt[0]) - clng), -180.0, 180.0)
                lat = _clamp(clat + scale_factor * (float(pt[1]) - clat), -90.0, 90.0)
                out.append([round(lng, 6), round(lat, 6)])
            if out and out[0] != out[-1]:
                out[-1] = list(out[0])
            scaled_rings.append(out)
        return scaled_rings

    g = deepcopy(geom)
    gtype = g.get("type")
    if gtype == "Feature":
        g["geometry"] = _scale_geojson_geometry(g.get("geometry") or {}, scale_factor)
        return g
    if gtype == "FeatureCollection":
        g["features"] = [_scale_geojson_geometry(f, scale_factor) for f in (g.get("features") or [])]
        return g
    if gtype == "Polygon":
        g["coordinates"] = _scale_single_polygon_rings(g.get("coordinates") or [])
    elif gtype == "MultiPolygon":
        g["coordinates"] = [_scale_single_polygon_rings(poly) for poly in (g.get("coordinates") or [])]

    ok, _ = validate_geojson_geometry(g)
    return g if ok else deepcopy(geom)


def validate_sensitivity_bounds(
    selected_parameters: Optional[List[str]] = None,
    lower_pct: float = DEFAULT_BOUND_LOWER_PCT,
    upper_pct: float = DEFAULT_BOUND_UPPER_PCT,
    parameter_bounds: Optional[Dict[str, Dict[str, float]]] = None,
    steps_per_parameter: int = 2,
    ensemble_samples: int = 0,
) -> Tuple[List[str], Dict[str, Tuple[float, float]], int]:
    """Validates sweep bounds, parameter names, and computational scenario budgets cleanly."""
    if lower_pct > 0.0 or lower_pct < -90.0:
        raise ValueError(f"lower_pct must be within [-90.0, 0.0], got {lower_pct}")
    if upper_pct < 0.0 or upper_pct > 200.0:
        raise ValueError(f"upper_pct must be within [0.0, 200.0], got {upper_pct}")
    if lower_pct > upper_pct:
        raise ValueError(f"lower_pct ({lower_pct}) cannot exceed upper_pct ({upper_pct})")
    if steps_per_parameter not in (2, 3, 5):
        raise ValueError("steps_per_parameter must be 2 (bounds), 3, or 5")
    if ensemble_samples < 0 or ensemble_samples > 50:
        raise ValueError("ensemble_samples must be between 0 and 50")

    params = list(selected_parameters) if selected_parameters else list(DEFAULT_SWEEP_PARAMETERS)
    if not params:
        raise ValueError("At least one sweepable parameter must be specified")

    bounds_map: Dict[str, Tuple[float, float]] = {}
    for p in params:
        meta = PARAMETER_UNCERTAINTY_REGISTER.get(p)
        if not meta:
            raise ValueError(f"Unknown uncertainty parameter '{p}'")
        if not meta["sweepable"]:
            raise ValueError(
                f"Parameter '{p}' is classified as '{meta['provenance']}' (non-sweepable without physical data)"
            )
        override = (parameter_bounds or {}).get(p)
        lo = float(override.get("lower_pct", lower_pct)) if override else float(lower_pct)
        hi = float(override.get("upper_pct", upper_pct)) if override else float(upper_pct)
        if lo > 0.0 or lo < -90.0 or hi < 0.0 or hi > 200.0 or lo > hi:
            raise ValueError(f"Invalid bounds for parameter '{p}': [{lo}, {hi}]")
        bounds_map[p] = (lo, hi)

    # Compute worst-case non-baseline scenario count cleanly before executing
    per_param_levels = 0
    for _, (lo, hi) in bounds_map.items():
        if abs(lo) > 1e-9 or abs(hi) > 1e-9:
            per_param_levels += 2 if steps_per_parameter == 2 else (steps_per_parameter - 1)
    total_estimated = 1 + per_param_levels + ensemble_samples
    if total_estimated > MAX_ALLOWED_SCENARIOS:
        raise ValueError(
            f"Requested sensitivity batch ({total_estimated} scenarios) exceeds cap ({MAX_ALLOWED_SCENARIOS})"
        )

    return params, bounds_map, total_estimated


def _evaluate_perturbed_run(
    label: str,
    perturbation_pcts: Dict[str, float],
    base_assets: List[Dict[str, Any]],
    base_edges: List[Dict[str, Any]],
    scenario_id: str,
    region: str,
    time_hour: int,
    cyclone_severity: str,
    base_surge_km: float,
    base_resources: Dict[str, int],
    strategy: str,
    base_hazard_geojson: Optional[Dict[str, Any]] = None,
    cyclone_center_lat: Optional[float] = None,
    cyclone_center_lng: Optional[float] = None,
    manual_fault_ids: Optional[List[str]] = None,
    repaired_ids: Optional[List[str]] = None,
    exposure_only: bool = False,
    preferred_solver: Optional[str] = None,
) -> Dict[str, Any]:
    """Propagates a single valid parameter perturbation through spatial exposure -> cascade -> optimizer."""
    assets_p = [dict(a) for a in base_assets]
    edges_p = [dict(e) for e in base_edges]
    res_p = dict(base_resources)
    cfg = CascadeModelConfig()

    if "asset_criticality" in perturbation_pcts:
        f = 1.0 + perturbation_pcts["asset_criticality"] / 100.0
        for a in assets_p:
            a["criticality"] = int(_clamp(round(int(a.get("criticality", 3)) * f), 1, 5))

    if "edge_weight" in perturbation_pcts:
        f = 1.0 + perturbation_pcts["edge_weight"] / 100.0
        for e in edges_p:
            e["weight"] = round(_clamp(float(e.get("weight", 1.0)) * f, 0.1, 1.0), 4)

    if "backup_duration" in perturbation_pcts:
        f = 1.0 + perturbation_pcts["backup_duration"] / 100.0
        for a in assets_p:
            base_cap = max(0, int(a.get("backup_cap_hours", 0)))
            a["backup_cap_hours"] = int(_clamp(round(base_cap * f), 0, 72))

    if "backup_capacity_floor" in perturbation_pcts:
        f = 1.0 + perturbation_pcts["backup_capacity_floor"] / 100.0
        cfg.backup_capacity_floor = round(_clamp(cfg.backup_capacity_floor * f, 0.05, 0.95), 4)

    if "repair_duration" in perturbation_pcts:
        f = 1.0 + perturbation_pcts["repair_duration"] / 100.0
        for a in assets_p:
            base_dur = max(1, int(a.get("repair_time_hrs", 4)))
            a["repair_time_hrs"] = int(_clamp(round(base_dur * f), 1, 72))

    if "repair_cost" in perturbation_pcts:
        f = 1.0 + perturbation_pcts["repair_cost"] / 100.0
        for a in assets_p:
            base_cost = max(1, int(a.get("repair_cost", 20)))
            a["repair_cost"] = int(_clamp(round(base_cost * f), 1, 10000))

    if "repair_resources" in perturbation_pcts:
        f = 1.0 + perturbation_pcts["repair_resources"] / 100.0
        for rk in RESOURCE_KEYS:
            base_avail = max(0, int(res_p.get(rk, 0)))
            if base_avail > 0:
                res_p[rk] = int(_clamp(round(base_avail * f), 0, 200))

    surge_km = float(base_surge_km)
    if "cyclone_surge_radius" in perturbation_pcts:
        f = 1.0 + perturbation_pcts["cyclone_surge_radius"] / 100.0
        surge_km = round(_clamp(surge_km * f, 0.5, 100.0), 3)

    hazard_geom = deepcopy(base_hazard_geojson) if base_hazard_geojson is not None else None
    if "flood_zone_scale" in perturbation_pcts and scenario_id == "flood":
        scale_f = _clamp(1.0 + perturbation_pcts["flood_zone_scale"] / 100.0, 0.5, 2.0)
        base_fgeom = hazard_geom or (DEFAULT_FLOOD_ZONES.get(region.lower()) or {}).get("geometry")
        if base_fgeom is not None:
            hazard_geom = _scale_geojson_geometry(base_fgeom, scale_f)

    # Execute actual spatial exposure model + double-buffered cascade + optimizer
    hazard_exp = resolve_spatial_hazard_exposure(
        scenario_id=scenario_id,
        assets=assets_p,
        region=region,
        cyclone_severity=cyclone_severity,
        surge_radius_km=surge_km,
        hazard_geojson=hazard_geom,
        cyclone_center_lat=cyclone_center_lat,
        cyclone_center_lng=cyclone_center_lng,
        exposure_only=exposure_only,
    )

    shocks = list(hazard_exp["shock_ids"])
    for m_id in manual_fault_ids or ():
        if m_id not in shocks:
            shocks.append(m_id)
    rep_set = set(repaired_ids or ())
    shocks = [s for s in shocks if s not in rep_set]

    engine = CascadeSimulationEngine(assets_p, edges_p, config=cfg)
    sim_out = engine.run_simulation(
        initial_disrupted_ids=shocks,
        time_hour=time_hour,
        manual_fault_ids=manual_fault_ids,
        repaired_ids=repaired_ids,
        config=cfg,
        hazard_exposure=hazard_exp,
    )
    opt = RecoveryOptimizer(sim_out["assets"], engine, simulation_context=engine.last_run_params)
    plan = opt.solve_recovery_plan(
        resources=res_p,
        strategy=strategy,
        preferred_solver=preferred_solver,
    )

    selected_ids = sorted(a["asset_id"] for a in plan["actions"] if a["is_feasible"])
    critical_ids = sorted(
        a["id"] for a in sim_out["assets"] if a.get("status") in ("disrupted", "at_risk", "degraded")
    )
    rank_by_asset = {a["asset_id"]: a["priority_rank"] for a in plan["actions"]}

    return {
        "label": label,
        "perturbations_pct": dict(perturbation_pcts),
        "resilience_score": float(sim_out["resilience_score"]),
        "exposed_count": len(hazard_exp.get("exposed_asset_ids") or []),
        "disrupted_count": int(sim_out["disrupted_count"]),
        "at_risk_count": int(sim_out["at_risk_count"]),
        "post_repair_resilience_pct": float(plan["post_repair_resilience_pct"]),
        "net_resilience_gain_pct": float(plan["net_resilience_gain_pct"]),
        "estimated_total_hours": int(plan["estimated_total_hours"]),
        "estimated_total_cost": int(plan["estimated_total_cost"]),
        "optimization_status": str(plan["optimization_status"]),
        "is_mathematically_optimal": bool(plan["is_mathematically_optimal"]),
        "selected_asset_ids": selected_ids,
        "critical_asset_ids": critical_ids,
        "rank_by_asset": rank_by_asset,
    }


def _jaccard_distance(a: List[str], b: List[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 0.0
    return round(1.0 - (len(sa & sb) / len(sa | sb)), 3)


def run_bounded_sensitivity_analysis(
    assets: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    scenario_id: str = "flood",
    region: str = "bhimavaram",
    time_hour: int = 0,
    cyclone_severity: str = "cat4",
    surge_radius_km: float = 12.0,
    resources: Optional[Dict[str, int]] = None,
    strategy: str = "bottleneck_cascade",
    selected_parameters: Optional[List[str]] = None,
    lower_pct: float = DEFAULT_BOUND_LOWER_PCT,
    upper_pct: float = DEFAULT_BOUND_UPPER_PCT,
    parameter_bounds: Optional[Dict[str, Dict[str, float]]] = None,
    steps_per_parameter: int = 2,
    ensemble_samples: int = 0,
    random_seed: int = 42,
    hazard_geojson: Optional[Dict[str, Any]] = None,
    cyclone_center_lat: Optional[float] = None,
    cyclone_center_lng: Optional[float] = None,
    manual_fault_ids: Optional[List[str]] = None,
    repaired_ids: Optional[List[str]] = None,
    exposure_only: bool = False,
    preferred_solver: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Executes bounded OAT parameter sweeps and optional seeded multi-parameter uniform exploration,
    propagating every scenario through spatial exposure, double-buffered cascade, and recovery optimization.
    """
    if strategy not in VALID_STRATEGIES:
        raise ValueError(f"Invalid recovery strategy '{strategy}'. Supported: {sorted(VALID_STRATEGIES)}")

    t0 = time.perf_counter()
    params, bounds_map, _ = validate_sensitivity_bounds(
        selected_parameters=selected_parameters,
        lower_pct=lower_pct,
        upper_pct=upper_pct,
        parameter_bounds=parameter_bounds,
        steps_per_parameter=steps_per_parameter,
        ensemble_samples=ensemble_samples,
    )

    res_clean = {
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
            if k in res_clean:
                res_clean[k] = max(1 if k == "max_shift_hours" else 0, int(v))

    baseline = _evaluate_perturbed_run(
        label="baseline_0pct",
        perturbation_pcts={},
        base_assets=assets,
        base_edges=edges,
        scenario_id=scenario_id,
        region=region,
        time_hour=time_hour,
        cyclone_severity=cyclone_severity,
        base_surge_km=surge_radius_km,
        base_resources=res_clean,
        strategy=strategy,
        base_hazard_geojson=hazard_geojson,
        cyclone_center_lat=cyclone_center_lat,
        cyclone_center_lng=cyclone_center_lng,
        manual_fault_ids=manual_fault_ids,
        repaired_ids=repaired_ids,
        exposure_only=exposure_only,
        preferred_solver=preferred_solver,
    )

    all_runs: List[Dict[str, Any]] = [baseline]
    parameter_impacts: List[Dict[str, Any]] = []

    for param in params:
        lo, hi = bounds_map[param]
        meta = PARAMETER_UNCERTAINTY_REGISTER[param]
        if abs(lo) <= 1e-9 and abs(hi) <= 1e-9:
            lower_run = baseline
            upper_run = baseline
        else:
            if steps_per_parameter == 2:
                pct_points = [lo, hi]
            else:
                pct_points = [
                    round(lo + (hi - lo) * i / (steps_per_parameter - 1), 2)
                    for i in range(steps_per_parameter)
                ]
                pct_points = [p for p in pct_points if abs(p) > 1e-9]

            sweep_runs = []
            for p_val in pct_points:
                r = _evaluate_perturbed_run(
                    label=f"oat:{param}:{p_val:+.1f}%",
                    perturbation_pcts={param: p_val},
                    base_assets=assets,
                    base_edges=edges,
                    scenario_id=scenario_id,
                    region=region,
                    time_hour=time_hour,
                    cyclone_severity=cyclone_severity,
                    base_surge_km=surge_radius_km,
                    base_resources=res_clean,
                    strategy=strategy,
                    base_hazard_geojson=hazard_geojson,
                    cyclone_center_lat=cyclone_center_lat,
                    cyclone_center_lng=cyclone_center_lng,
                    manual_fault_ids=manual_fault_ids,
                    repaired_ids=repaired_ids,
                    exposure_only=exposure_only,
                    preferred_solver=preferred_solver,
                )
                sweep_runs.append(r)
                all_runs.append(r)
            lower_run = min(sweep_runs, key=lambda x: x["perturbations_pct"].get(param, 0.0))
            upper_run = max(sweep_runs, key=lambda x: x["perturbations_pct"].get(param, 0.0))

        base_res = baseline["resilience_score"]
        d_lo = round(lower_run["resilience_score"] - base_res, 1)
        d_hi = round(upper_run["resilience_score"] - base_res, 1)
        abs_swing = round(max(abs(d_lo), abs(d_hi)), 1)
        rel_swing = round((abs_swing / base_res) * 100.0, 2) if base_res > 0 else 0.0

        mk_swing = max(
            abs(lower_run["estimated_total_hours"] - baseline["estimated_total_hours"]),
            abs(upper_run["estimated_total_hours"] - baseline["estimated_total_hours"]),
        )
        jaccard = max(
            _jaccard_distance(baseline["selected_asset_ids"], lower_run["selected_asset_ids"]),
            _jaccard_distance(baseline["selected_asset_ids"], upper_run["selected_asset_ids"]),
        )
        prio_changed = (
            lower_run["rank_by_asset"] != baseline["rank_by_asset"]
            or upper_run["rank_by_asset"] != baseline["rank_by_asset"]
        )

        parameter_impacts.append({
            "parameter": param,
            "label": meta["label"],
            "provenance": meta["provenance"],
            "lower_bound_pct": lo,
            "upper_bound_pct": hi,
            "lower_resilience_pct": lower_run["resilience_score"],
            "baseline_resilience_pct": base_res,
            "upper_resilience_pct": upper_run["resilience_score"],
            "resilience_delta_lower_pct": d_lo,
            "resilience_delta_upper_pct": d_hi,
            "absolute_resilience_swing_pct": abs_swing,
            "relative_resilience_swing_pct": rel_swing,
            "lower_makespan_hrs": lower_run["estimated_total_hours"],
            "upper_makespan_hrs": upper_run["estimated_total_hours"],
            "makespan_swing_hrs": mk_swing,
            "selected_actions_jaccard_distance": jaccard,
            "priority_order_changed": prio_changed,
        })

    # Optional seeded multi-parameter joint sampling over bounded uniform [lo, hi] (NOT probability distributions)
    if ensemble_samples > 0:
        rng = random.Random(int(random_seed))
        for idx in range(ensemble_samples):
            joint = {
                p: round(rng.uniform(bounds_map[p][0], bounds_map[p][1]), 2)
                for p in params
                if abs(bounds_map[p][0]) > 1e-9 or abs(bounds_map[p][1]) > 1e-9
            }
            if not joint:
                joint_run = dict(baseline, label=f"ensemble_{idx + 1}")
            else:
                joint_run = _evaluate_perturbed_run(
                    label=f"ensemble_{idx + 1}_seed_{random_seed}",
                    perturbation_pcts=joint,
                    base_assets=assets,
                    base_edges=edges,
                    scenario_id=scenario_id,
                    region=region,
                    time_hour=time_hour,
                    cyclone_severity=cyclone_severity,
                    base_surge_km=surge_radius_km,
                    base_resources=res_clean,
                    strategy=strategy,
                    base_hazard_geojson=hazard_geojson,
                    cyclone_center_lat=cyclone_center_lat,
                    cyclone_center_lng=cyclone_center_lng,
                    manual_fault_ids=manual_fault_ids,
                    repaired_ids=repaired_ids,
                    exposure_only=exposure_only,
                    preferred_solver=preferred_solver,
                )
            all_runs.append(joint_run)

    # Rank impacts cleanly descending by absolute resilience swing, then makespan & action shift
    parameter_impacts.sort(
        key=lambda x: (
            -x["absolute_resilience_swing_pct"],
            -x["makespan_swing_hrs"],
            -x["selected_actions_jaccard_distance"],
            x["parameter"],
        )
    )
    for idx, item in enumerate(parameter_impacts, start=1):
        item["impact_rank"] = idx

    # Envelope aggregates across all evaluated scenarios
    res_vals = [r["resilience_score"] for r in all_runs]
    post_vals = [r["post_repair_resilience_pct"] for r in all_runs]
    mk_vals = [r["estimated_total_hours"] for r in all_runs]
    infeasible_runs = [
        {"label": r["label"], "perturbations_pct": r["perturbations_pct"]}
        for r in all_runs
        if r["optimization_status"] == "INFEASIBLE_UNDER_CONSTRAINTS"
    ]

    # Recommendation & critical asset robustness (M2.4.4)
    total_n = len(all_runs)
    asset_name_map = {a["id"]: a.get("name", a["id"]) for a in assets}
    asset_sector_map = {a["id"]: a.get("sector", "GEN") for a in assets}
    union_candidates = sorted(
        {aid for r in all_runs for aid in r["rank_by_asset"].keys()}
    )
    base_sel = set(baseline["selected_asset_ids"])
    action_robustness = []
    for aid in union_candidates:
        sel_cnt = sum(1 for r in all_runs if aid in r["selected_asset_ids"])
        crit_cnt = sum(1 for r in all_runs if aid in r["critical_asset_ids"])
        ranks = [r["rank_by_asset"][aid] for r in all_runs if aid in r["rank_by_asset"]]
        in_base = aid in base_sel
        matches_base = sum(1 for r in all_runs if (aid in r["selected_asset_ids"]) == in_base)
        rank_vol = (max(ranks) - min(ranks)) if ranks else 0
        action_robustness.append({
            "asset_id": aid,
            "asset_name": asset_name_map.get(aid, aid),
            "sector": asset_sector_map.get(aid, "GEN"),
            "selected_count": sel_cnt,
            "total_scenarios": total_n,
            "selection_frequency_pct": round((sel_cnt / total_n) * 100.0, 1),
            "selection_stability_index": round(matches_base / total_n, 3),
            "critical_persistence_pct": round((crit_cnt / total_n) * 100.0, 1),
            "always_critical": crit_cnt == total_n,
            "rank_min": min(ranks) if ranks else None,
            "rank_baseline": baseline["rank_by_asset"].get(aid),
            "rank_max": max(ranks) if ranks else None,
            "rank_volatility": rank_vol,
            "priority_changed": rank_vol > 0,
        })

    action_robustness.sort(
        key=lambda x: (-x["selection_frequency_pct"], -x["critical_persistence_pct"], x["asset_id"])
    )
    volatile_actions = [a for a in action_robustness if a["priority_changed"]]
    always_critical_assets = [a["asset_id"] for a in action_robustness if a["always_critical"]]

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    base_res = baseline["resilience_score"]
    min_res = min(res_vals)
    max_res = max(res_vals)

    return {
        "region": region.lower(),
        "scenario_id": scenario_id,
        "sim_time_hour": time_hour,
        "active_strategy": strategy,
        "methodology_mode": "bounded_oat_plus_seeded_uniform" if ensemble_samples > 0 else "bounded_oat_sweep",
        "random_seed": int(random_seed) if ensemble_samples > 0 else None,
        "ensemble_samples": ensemble_samples,
        "total_scenarios_evaluated": total_n,
        "compute_time_ms": elapsed_ms,
        "envelope": {
            "baseline_resilience_pct": base_res,
            "min_resilience_pct": min_res,
            "max_resilience_pct": max_res,
            "resilience_span_pct": round(max_res - min_res, 1),
            "relative_span_pct": round(((max_res - min_res) / base_res) * 100.0, 2) if base_res > 0 else 0.0,
            "baseline_post_repair_resilience_pct": baseline["post_repair_resilience_pct"],
            "min_post_repair_resilience_pct": min(post_vals),
            "max_post_repair_resilience_pct": max(post_vals),
            "baseline_makespan_hrs": baseline["estimated_total_hours"],
            "min_makespan_hrs": min(mk_vals),
            "max_makespan_hrs": max(mk_vals),
            "infeasible_scenarios_count": len(infeasible_runs),
            "infeasible_rate_pct": round((len(infeasible_runs) / total_n) * 100.0, 1),
        },
        "parameter_impacts": parameter_impacts,
        "recommendation_robustness": {
            "stability_definition": (
                "selection_stability_index = fraction of bounded scenarios where asset selection matches baseline; "
                "rank_volatility = max(rank) - min(rank) across scenarios. "
                "Not a calibrated probability of real-world outcomes."
            ),
            "frequently_selected_actions": [a for a in action_robustness if a["selection_frequency_pct"] >= 50.0],
            "all_candidate_actions": action_robustness,
            "priority_volatile_assets": [a["asset_id"] for a in volatile_actions],
            "always_critical_assets": always_critical_assets,
            "infeasible_scenarios": infeasible_runs[:20],
        },
        "uncertainty_register": list(PARAMETER_UNCERTAINTY_REGISTER.values()),
        "scientific_disclaimer": (
            "BOUNDED SENSITIVITY UNDER SYNTHETIC MODEL ASSUMPTIONS: Ranges represent deterministic "
            "exploratory perturbations (e.g., +/-20%), NOT empirical probability distributions, "
            "calibrated confidence intervals, or validated real-world disaster forecasts."
        ),
    }
