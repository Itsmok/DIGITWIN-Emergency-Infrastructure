"""
DIGITWIN: Incident & Recovery Report Export Router
Generates technical assessment reports in CSV and Printable Executive HTML (PDF-ready)
formats for emergency authorities, using shared simulation logic and safe encoding.
"""

import io
import csv
import html
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query, Request, Response
from app.core.security import (
    enforce_scope_access,
    get_client_ip,
    normalize_scope_token,
    parse_allowed_scopes,
    resolve_principal,
)
from app.database import db_evaluate_spatial_hazard, db_get_all_assets, db_get_all_edges, db_get_gis_dataset, db_get_scenario, db_write_audit_log
from app.core.graph_engine import CascadeSimulationEngine
from app.core.optimizer import RecoveryOptimizer

router = APIRouter(prefix="/export", tags=["Export"])


def _safe_csv_cell(value) -> str:
    """Neutralizes spreadsheet formula injection for untrusted strings."""
    s = str(value if value is not None else "")
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def _compute_export_bundle(scenario_id: str, region: str, time_hour: int, cyclone_severity: str, surge_radius_km: float):
    scenario = db_get_scenario(scenario_id)
    scenario_name = scenario["name"] if scenario else "Baseline Normal"
    target_region = region.lower() if region and region.lower() != "all" else None
    assets = db_get_all_assets(region=target_region)
    hazard_exposure = db_evaluate_spatial_hazard(
        scenario_id=scenario_id,
        assets=assets,
        region=region,
        cyclone_severity=cyclone_severity,
        surge_radius_km=surge_radius_km,
    )
    disruptions = list(hazard_exposure["shock_ids"])
    if scenario_id not in ("flood", "cyclone", "grid_trip", "normal") and scenario:
        disruptions = list(scenario["initial_disruptions"])

    edges = db_get_all_edges()

    asset_ids_in_scope = {a["id"] for a in assets}
    scoped_edges = [
        e for e in edges
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope
        and (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    engine = CascadeSimulationEngine(assets, scoped_edges)
    sim_ctx = {
        "initial_disrupted_ids": list(disruptions),
        "time_hour": time_hour,
        "manual_fault_ids": [],
        "repaired_ids": [],
        "hazard_exposure": hazard_exposure,
    }
    sim = engine.run_simulation(initial_disrupted_ids=disruptions, time_hour=time_hour, hazard_exposure=hazard_exposure)
    optimizer = RecoveryOptimizer(sim["assets"], engine, simulation_context=sim_ctx)
    plan = optimizer.solve_recovery_plan()
    return scenario_name, sim, plan


def _resolve_export_gis_provenance(dataset_id: Optional[str], principal: dict, request: Request) -> Optional[dict]:
    """Loads optional GIS dataset provenance while enforcing district jurisdiction scope."""
    if not dataset_id:
        return None
    gis_prov = db_get_gis_dataset(dataset_id)
    if not gis_prov:
        return None
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if allowed is not None:
        dists = gis_prov.get("provenance", {}).get("districts") or []
        if not dists or any(normalize_scope_token(d) not in allowed for d in dists):
            enforce_scope_access(
                principal,
                target_district=(dists[0] if dists else "unspecified"),
                request=request,
                resource_id=dataset_id,
            )
    return gis_prov


@router.get("/report/csv")
def export_assets_csv(
    request: Request,
    scenario_id: str = Query("flood", description="Disaster scenario ID"),
    region: str = Query("bhimavaram", description="Region name"),
    time_hour: int = Query(0, ge=0, le=24, description="Simulation hour"),
    cyclone_severity: str = Query("cat4", description="Cyclone intensity"),
    surge_radius_km: float = Query(12.0, ge=0.0, le=100.0, description="Storm surge radius (km)"),
    dataset_id: Optional[str] = Query(None, description="Optional onboarded GIS dataset provenance ID"),
    principal: dict = Depends(resolve_principal),
):
    """Downloads comprehensive disaster assessment and prioritized recovery report as CSV."""
    enforce_scope_access(principal, target_region=region, request=request, resource_id=region)
    gis_prov = _resolve_export_gis_provenance(dataset_id, principal, request)
    scenario_name, sim, plan = _compute_export_bundle(scenario_id, region, time_hour, cyclone_severity, surge_radius_km)
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="REPORT_EXPORT",
        resource_type="csv",
        resource_id=f"{region}:{scenario_id}",
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"CSV exported at T+{time_hour}h",
    )

    output = io.StringIO()
    writer = csv.writer(output)
    now_utc = datetime.now(timezone.utc)
    timestamp_str = now_utc.strftime("%Y-%m-%d %H:%M:%S UTC")

    writer.writerow(["================================================================="])
    writer.writerow(["DIGITWIN: EMERGENCY INFRASTRUCTURE DAMAGE & RECOVERY ASSESSMENT REPORT"])
    writer.writerow(["================================================================="])
    writer.writerow(["Generated At", timestamp_str])
    writer.writerow(["Target Authority", "Andhra Pradesh State Disaster Management Authority (APSDMA) - Technical Demonstration"])
    writer.writerow(["Active Hazard Scenario", _safe_csv_cell(scenario_name)])
    writer.writerow(["Assessment District / Region", _safe_csv_cell(region.upper())])
    writer.writerow(["Simulation Time Offset", f"T + {time_hour}:00 Hours"])
    writer.writerow(["Overall Grid Resilience Score", f"{sim['resilience_score']}%"])
    writer.writerow(["Total Infrastructure Assets", len(sim["assets"])])
    writer.writerow(["Operational Assets", sim["operational_count"]])
    writer.writerow(["At-Risk / Degraded Assets", sim["at_risk_count"]])
    writer.writerow(["Disrupted / Blacked-Out Assets", sim["disrupted_count"]])
    writer.writerow(["Solver Algorithm", plan["solver_engine"]])
    writer.writerow([
        "Data Disclaimer",
        "EXPERIMENTAL DECISION-SUPPORT PROTOTYPE. All demonstration data and simulation outputs are simulated and not official government data or forecasts."
    ])
    if gis_prov:
        writer.writerow([
            "Onboarded GIS Provenance",
            _safe_csv_cell(f"{gis_prov['id']} | {gis_prov['dataset_name']} v{gis_prov['dataset_version']} | Dept={gis_prov['source_department']} | CRS={gis_prov['crs']}"),
        ])
    else:
        writer.writerow(["Dataset Provenance Tier", "Synthetic [DEMO] Corridor (Bhimavaram 22 / Palakollu 10)"])
    writer.writerow([])

    writer.writerow(["--- SECTION 1: ASSET TELEMETRY & CASCADING FAILURE ANALYSIS ---"])
    writer.writerow([
        "Asset ID", "Asset Name", "Sector", "Region", "Operational Status",
        "Capacity (%)", "Criticality (1-5)", "Backup Hours Max", "Backup Hours Left",
        "Repair Est (Hrs)", "Repair Cost ($k)", "Failure Cause / Cascading Reason", "Downstream Impact"
    ])

    for a in sim["assets"]:
        writer.writerow([
            _safe_csv_cell(a["id"]),
            _safe_csv_cell(a["name"]),
            _safe_csv_cell(a["sector"]),
            _safe_csv_cell(a.get("region", region)),
            a["status"].upper(),
            f"{a.get('operational_capacity', 100.0):.1f}%",
            a["criticality"],
            a.get("backup_cap_hours", 0),
            a.get("backup_hours_left", 0),
            a.get("repair_time_hrs", 4),
            a.get("repair_cost", 50),
            _safe_csv_cell(a.get("failure_reason") or "Nominal Operating Parameters"),
            _safe_csv_cell(a.get("downstream_benefit", "General Public Supply")),
        ])
    writer.writerow([])

    writer.writerow(["--- SECTION 2: OPTIMAL RECOVERY ACTION DISPATCH QUEUE ---"])
    writer.writerow([
        "Priority Rank", "Asset ID", "Asset Name", "Sector", "Feasibility Status",
        "Restoration Score", "Downstream Beneficiaries", "Required Teams", "Required Techs",
        "Required Vehicles", "Required Heavy Equip", "Required Pumps", "Required Generators",
        "Recommended Action", "Prioritization Rationale", "Constraint Notes"
    ])

    for act in plan["actions"]:
        writer.writerow([
            act["priority_rank"],
            _safe_csv_cell(act["asset_id"]),
            _safe_csv_cell(act["asset_name"]),
            _safe_csv_cell(act["sector"]),
            "FEASIBLE (SCHEDULED)" if act["is_feasible"] else "BLOCKED (CONSTRAINT REACHED)",
            act["restoration_score"],
            act["downstream_beneficiaries_count"],
            act["required_teams"],
            act["required_techs"],
            act["required_vehicles"],
            act["required_heavy"],
            act["required_pumps"],
            act["required_generators"],
            _safe_csv_cell(act["recommended_action"]),
            _safe_csv_cell(act["priority_rationale"]),
            _safe_csv_cell(act.get("blocked_reason") or "Resources Allocated"),
        ])
    writer.writerow([])

    writer.writerow(["--- SECTION 3: RECOVERY STRATEGY TRADE-OFF COMPARISON ---"])
    writer.writerow(["Strategy Identifier", "Strategy Description", "Restored Assets", "Projected Resilience Gain", "Est Repair Time", "Est Cost"])
    for comp in (plan.get("strategy_comparisons") or []):
        writer.writerow([
            _safe_csv_cell(comp["strategy_id"]),
            _safe_csv_cell(comp["strategy_name"]),
            comp["restored_assets_count"],
            comp["projected_resilience_gain"],
            comp["estimated_repair_hours"],
            comp["estimated_cost_k"],
        ])

    safe_region = "".join(c for c in region if c.isalnum() or c in ("-", "_")) or "region"
    filename = f"DIGITWIN_Assessment_Report_{safe_region}_{now_utc.strftime('%Y%m%d_%H%M%S')}.csv"

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/report/html")
def export_report_html(
    request: Request,
    scenario_id: str = Query("flood", description="Disaster scenario ID"),
    region: str = Query("bhimavaram", description="Region name"),
    time_hour: int = Query(0, ge=0, le=24, description="Simulation hour"),
    cyclone_severity: str = Query("cat4", description="Cyclone intensity"),
    surge_radius_km: float = Query(12.0, ge=0.0, le=100.0, description="Storm surge radius (km)"),
    dataset_id: Optional[str] = Query(None, description="Optional onboarded GIS dataset provenance ID"),
    principal: dict = Depends(resolve_principal),
):
    """Renders an executive print-ready HTML disaster assessment report (suitable for Print -> PDF)."""
    enforce_scope_access(principal, target_region=region, request=request, resource_id=region)
    gis_prov = _resolve_export_gis_provenance(dataset_id, principal, request)
    scenario_name, sim, plan = _compute_export_bundle(scenario_id, region, time_hour, cyclone_severity, surge_radius_km)
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="REPORT_EXPORT",
        resource_type="html",
        resource_id=f"{region}:{scenario_id}",
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"Printable HTML report rendered at T+{time_hour}h",
    )
    timestamp_str = datetime.now(timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    e = html.escape

    asset_rows = "".join([
        f"""
        <tr class="{'bg-red-950/20 text-red-300' if a['status'] == 'disrupted' else ('bg-amber-950/20 text-amber-300' if a['status'] in ('at_risk', 'degraded') else 'text-slate-300')}">
            <td class="p-2 font-mono text-xs">{e(a['id'])}</td>
            <td class="p-2 font-bold text-xs">{e(a['name'])}</td>
            <td class="p-2 text-xs">{e(a['sector'])}</td>
            <td class="p-2 text-xs font-semibold uppercase">{e(a['status'])}</td>
            <td class="p-2 text-xs">{a.get('operational_capacity', 100.0):.0f}%</td>
            <td class="p-2 text-xs">{'★' * int(a['criticality'])}</td>
            <td class="p-2 text-xs">{a.get('repair_time_hrs', 4)}h</td>
            <td class="p-2 text-xs">${a.get('repair_cost', 50)}k</td>
            <td class="p-2 text-xs">{e(a.get('failure_reason') or 'Nominal')}</td>
        </tr>
        """
        for a in sim["assets"]
    ])

    recovery_rows = "".join([
        f"""
        <tr class="{'bg-cyan-950/30' if act['priority_rank'] == 1 else ''}">
            <td class="p-2 font-mono font-bold text-cyan-400">#{act['priority_rank']}</td>
            <td class="p-2 font-semibold text-xs text-white">{e(act['asset_name'])}</td>
            <td class="p-2 text-xs">{e(act['sector'])}</td>
            <td class="p-2 text-xs font-mono font-bold">{act['restoration_score']}</td>
            <td class="p-2 text-xs text-emerald-400">+{act['downstream_beneficiaries_count']} nodes</td>
            <td class="p-2 text-xs font-bold { 'text-emerald-400' if act['is_feasible'] else 'text-rose-400' }">
                { 'FEASIBLE' if act['is_feasible'] else 'BLOCKED' }
            </td>
            <td class="p-2 text-xs text-slate-300">{e(act['recommended_action'])}</td>
            <td class="p-2 text-xs text-slate-400">{e(act['priority_rationale'])}</td>
        </tr>
        """
        for act in plan["actions"][:15]
    ])

    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>DIGITWIN Executive Assessment Report - {e(region.upper())}</title>
        <script src="/vendor/tailwind.min.js"></script>
        <style>
            @media print {{
                body {{ background: #ffffff !important; color: #000000 !important; }}
                .no-print {{ display: none !important; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th, td {{ border: 1px solid #cbd5e1 !important; color: #0f172a !important; }}
            }}
        </style>
    </head>
    <body class="bg-[#0a0f1d] text-slate-100 p-8 font-sans max-w-6xl mx-auto space-y-6">
        <div class="flex items-center justify-between border-b border-slate-700 pb-4">
            <div>
                <h1 class="text-2xl font-black tracking-tight text-white">DIGI<span class="text-cyan-400">TWIN</span> DISASTER ASSESSMENT & RECOVERY REPORT</h1>
                <p class="text-xs text-slate-400 mt-1">Prepared for Technical Demonstration to Andhra Pradesh State Disaster Management Authority (APSDMA)</p>
            </div>
            <div class="text-right no-print">
                <button onclick="window.print()" class="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-slate-950 font-bold text-xs shadow">
                    Print / Save as PDF
                </button>
            </div>
        </div>

        <div class="p-4 rounded-xl bg-rose-950/30 border border-rose-800/50 text-xs text-rose-300">
            <strong>OFFICIAL EVALUATION DISCLAIMER:</strong> This application is an experimental decision-support prototype developed for technical demonstration. Demonstration data and simulation outputs are not official government data, operational disaster forecasts or emergency instructions. All results require validation before real-world use.
        </div>

        <div class="p-3 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-300 font-mono">
            <strong>PROVENANCE:</strong> {e(f"{gis_prov['id']} | {gis_prov['dataset_name']} v{gis_prov['dataset_version']} | Dept={gis_prov['source_department']} | CRS={gis_prov['crs']}") if gis_prov else "Synthetic [DEMO] Corridor (Bhimavaram 22 / Palakollu 10)"}
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div class="p-3 rounded-lg bg-slate-900 border border-slate-800">
                <div class="text-[10px] text-slate-400 uppercase font-mono">Region</div>
                <div class="text-lg font-bold text-white capitalize">{e(region)}</div>
            </div>
            <div class="p-3 rounded-lg bg-slate-900 border border-slate-800">
                <div class="text-[10px] text-slate-400 uppercase font-mono">Active Hazard (T+{time_hour}h)</div>
                <div class="text-sm font-bold text-cyan-300 truncate">{e(scenario_name)}</div>
            </div>
            <div class="p-3 rounded-lg bg-slate-900 border border-slate-800">
                <div class="text-[10px] text-slate-400 uppercase font-mono">Grid Resilience</div>
                <div class="text-xl font-black text-emerald-400">{sim['resilience_score']}%</div>
            </div>
            <div class="p-3 rounded-lg bg-slate-900 border border-slate-800">
                <div class="text-[10px] text-slate-400 uppercase font-mono">Assets Disrupted</div>
                <div class="text-xl font-black text-rose-400">{sim['disrupted_count']} / {len(sim['assets'])}</div>
            </div>
        </div>

        <div>
            <h2 class="text-base font-bold text-white mb-2">1. Sector-Wise Critical Infrastructure Telemetry (Simulated)</h2>
            <div class="overflow-x-auto border border-slate-800 rounded-xl">
                <table class="w-full text-left border-collapse text-xs">
                    <thead class="bg-slate-900 text-slate-400 border-b border-slate-800">
                        <tr>
                            <th class="p-2">ID</th>
                            <th class="p-2">Asset Name</th>
                            <th class="p-2">Sector</th>
                            <th class="p-2">Status</th>
                            <th class="p-2">Capacity</th>
                            <th class="p-2">Crit</th>
                            <th class="p-2">Repair Est</th>
                            <th class="p-2">Cost</th>
                            <th class="p-2">Failure Cause / Upstream Link</th>
                        </tr>
                    </thead>
                    <tbody>
                        {asset_rows}
                    </tbody>
                </table>
            </div>
        </div>

        <div>
            <h2 class="text-base font-bold text-white mb-2">2. Prioritized Recovery Action Plan ({e(plan['solver_engine'])})</h2>
            <div class="overflow-x-auto border border-slate-800 rounded-xl">
                <table class="w-full text-left border-collapse text-xs">
                    <thead class="bg-slate-900 text-slate-400 border-b border-slate-800">
                        <tr>
                            <th class="p-2">Rank</th>
                            <th class="p-2">Target Asset</th>
                            <th class="p-2">Sector</th>
                            <th class="p-2">Score</th>
                            <th class="p-2">Multiplier</th>
                            <th class="p-2">Status</th>
                            <th class="p-2">Action Dispatched</th>
                            <th class="p-2">Strategic Rationale</th>
                        </tr>
                    </thead>
                    <tbody>
                        {recovery_rows}
                    </tbody>
                </table>
            </div>
        </div>

        <div class="border-t border-slate-800 pt-4 flex justify-between text-[11px] text-slate-500 font-mono">
            <span>Generated: {timestamp_str}</span>
            <span>DIGITWIN Platform v1.0 • APSDMA Technical Evaluation Prototype</span>
        </div>
    </body>
    </html>
    """
    return Response(content=html_content, media_type="text/html")
