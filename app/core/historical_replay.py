"""
DIGITWIN: Retrospective Historical Validation Replay & Calibration Engine (Phase 6 / Roadmap T6.1 & T4.2)

Evaluates deterministic cascade model agreement against timestamped historical outage
and restoration records WITHOUT inventing real-world accuracy claims or pre-fitting
uncalibrated synthetic data.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core.graph_engine import CascadeSimulationEngine
from app.core.spatial_hazard import resolve_spatial_hazard_exposure


def evaluate_historical_replay(event_payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Replays a structured historical event benchmark JSON against CascadeSimulationEngine:
    - Computes exact checkpoint state agreement (%) across (asset_id, time_hour)
    - Computes binary disruption confusion metrics (TP, FP, TN, FN, Precision, Recall, F1)
    - Computes Mean Absolute Error (MAE hours) where observed_restore_hour is supplied
    - Flags false-positive & false-negative cascades plus per-asset residual diagnostics.
    """
    meta = event_payload.get("event_metadata") or {}
    assets = list(event_payload.get("assets") or [])
    edges = list(event_payload.get("edges") or [])
    checkpoints = list(event_payload.get("checkpoints") or [])

    if not assets or not checkpoints:
        raise ValueError("Historical event payload must include non-empty 'assets' and 'checkpoints'.")

    scenario_id = str(meta.get("scenario_id") or "cyclone")
    region = str(meta.get("region") or "bhimavaram")
    sev = str(meta.get("cyclone_severity") or "cat4")
    surge_km = float(meta.get("surge_radius_km", 12.0))
    hazard_geojson = meta.get("hazard_geojson")
    manual_shocks = list(meta.get("initial_shock_ids") or [])

    hazard_exp = resolve_spatial_hazard_exposure(
        scenario_id=scenario_id,
        assets=assets,
        region=region,
        cyclone_severity=sev,
        surge_radius_km=surge_km,
        hazard_geojson=hazard_geojson,
    )
    shocks = manual_shocks if manual_shocks else list(hazard_exp["shock_ids"])

    total_obs = 0
    exact_matches = 0
    tp = fp = tn = fn = 0
    false_positive_cascades: List[Dict[str, Any]] = []
    false_negative_cascades: List[Dict[str, Any]] = []

    for cp in sorted(checkpoints, key=lambda c: int(c.get("time_hour", 0))):
        hr = max(0, min(24, int(cp.get("time_hour", 0))))
        observed = cp.get("observed_states") or {}
        sim = CascadeSimulationEngine(assets, edges).run_simulation(
            initial_disrupted_ids=shocks,
            time_hour=hr,
            repaired_ids=cp.get("repaired_ids"),
            hazard_exposure=hazard_exp,
        )
        sim_map = {a["id"]: a["status"] for a in sim["assets"]}

        for aid, obs_state in sorted(observed.items()):
            if aid not in sim_map:
                continue
            sim_state = sim_map[aid]
            obs_norm = str(obs_state).strip().lower()
            total_obs += 1
            if sim_state == obs_norm:
                exact_matches += 1

            obs_bad = obs_norm in ("disrupted", "at_risk", "degraded")
            sim_bad = sim_state in ("disrupted", "at_risk", "degraded")
            if obs_bad and sim_bad:
                tp += 1
            elif (not obs_bad) and sim_bad:
                fp += 1
                false_positive_cascades.append({"hour": hr, "asset_id": aid, "observed": obs_norm, "simulated": sim_state})
            elif obs_bad and (not sim_bad):
                fn += 1
                false_negative_cascades.append({"hour": hr, "asset_id": aid, "observed": obs_norm, "simulated": sim_state})
            else:
                tn += 1

    if total_obs == 0:
        raise ValueError("Zero matching (asset_id, checkpoint) observations found.")

    state_agreement_pct = round((exact_matches / total_obs) * 100.0, 2)
    precision = round((tp / (tp + fp)), 4) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    recall = round((tp / (tp + fn)), 4) if (tp + fn) > 0 else 1.0
    f1 = round((2 * precision * recall / (precision + recall)), 4) if (precision + recall) > 0 else 0.0

    # Restoration timeline MAE diagnostics (if observed_restoration_hours supplied)
    obs_mttr = event_payload.get("observed_restoration_hours") or {}
    asset_by_id = {a["id"]: a for a in assets}
    mttr_errors: List[float] = []
    mttr_details: List[Dict[str, Any]] = []
    for aid, obs_hr in sorted(obs_mttr.items()):
        if aid in asset_by_id:
            model_hr = float(asset_by_id[aid].get("repair_time_hrs", 4))
            err = abs(model_hr - float(obs_hr))
            mttr_errors.append(err)
            mttr_details.append({"asset_id": aid, "observed_hrs": float(obs_hr), "model_hrs": model_hr, "abs_error_hrs": round(err, 2)})

    mttr_mae = round(sum(mttr_errors) / len(mttr_errors), 2) if mttr_errors else None

    return {
        "event_name": meta.get("event_name", "Unnamed Replay Event"),
        "provenance_tier": meta.get("provenance_tier", "synthetic_benchmark_template"),
        "region": region,
        "scenario_id": scenario_id,
        "total_asset_hour_observations": total_obs,
        "exact_state_agreement_pct": state_agreement_pct,
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "disruption_precision": precision,
        "disruption_recall": recall,
        "disruption_f1": f1,
        "mttr_mae_hours": mttr_mae,
        "mttr_comparisons": mttr_details,
        "false_positive_cascades": false_positive_cascades[:25],
        "false_negative_cascades": false_negative_cascades[:25],
        "calibration_notice": (
            "Replay metrics evaluate agreement against the supplied historical payload; "
            "synthetic benchmark templates do not constitute empirical real-world validation."
        ),
    }
