"""
DIGITWIN: Incident & Recovery Report Export Router
Generates technical assessment reports in CSV, Printable Executive HTML (PDF-ready),
and structured JSON summary formats for emergency authorities.
"""

import io
import csv
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Response, Query
from app.database import db_get_all_assets, db_get_all_edges, db_get_scenario
from app.core.graph_engine import CascadeSimulationEngine
from app.core.optimizer import RecoveryOptimizer

router = APIRouter(prefix="/export", tags=["Export"])

@router.get("/report/csv")
def export_assets_csv(
    scenario_id: str = Query("flood", description="Disaster scenario ID"),
    region: str = Query("bhimavaram", description="Region name"),
    time_hour: int = Query(0, description="Simulation hour")
):
    """
    Downloads comprehensive disaster assessment, cascading failure,
    and prioritized recovery report as a standardized CSV file.
    """
    scenario = db_get_scenario(scenario_id)
    scenario_name = scenario["name"] if scenario else "Baseline Normal"
    disruptions = list(scenario["initial_disruptions"]) if scenario else []

    target_region = region.lower() if region and region.lower() != "all" else None
    assets = db_get_all_assets(region=target_region)
    edges = db_get_all_edges()

    asset_ids_in_scope = set(a["id"] for a in assets)
    scoped_edges = [
        e for e in edges
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope and
           (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    engine = CascadeSimulationEngine(assets, scoped_edges)
    sim = engine.run_simulation(initial_disrupted_ids=disruptions, time_hour=time_hour)
    optimizer = RecoveryOptimizer(sim["assets"], engine)
    plan = optimizer.solve_recovery_plan()

    output = io.StringIO()
    writer = csv.writer(output)

    # 1. Header Metadata Section
    timestamp_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    writer.writerow(["================================================================="])
    writer.writerow(["DIGITWIN: EMERGENCY INFRASTRUCTURE DAMAGE & RECOVERY ASSESSMENT REPORT"])
    writer.writerow(["================================================================="])
    writer.writerow(["Generated At", timestamp_str])
    writer.writerow(["Target Authority", "Andhra Pradesh State Disaster Management Authority (APSDMA) - Technical Demonstration"])
    writer.writerow(["Active Hazard Scenario", scenario_name])
    writer.writerow(["Assessment District / Region", region.upper()])
    writer.writerow(["Simulation Time Offset", f"T + {time_hour}:00 Hours"])
    writer.writerow(["Overall Grid Resilience Score", f"{sim['resilience_score']}%"])
    writer.writerow(["Total Infrastructure Assets", len(sim["assets"])])
    writer.writerow(["Operational Assets", sim["operational_count"]])
    writer.writerow(["At-Risk / Degraded Assets", sim["at_risk_count"]])
    writer.writerow(["Disrupted / Blacked-Out Assets", sim["disrupted_count"]])
    writer.writerow(["Solver Algorithm", plan["solver_engine"]])
    writer.writerow(["Data Disclaimer", "EXPERIMENTAL DECISION-SUPPORT PROTOTYPE. All demonstration data and simulation results are simulated and require physical operational validation before emergency deployment."])
    writer.writerow([])

    # 2. Infrastructure Asset Telemetry Table
    writer.writerow(["--- SECTION 1: ASSET TELEMETRY & CASCADING FAILURE ANALYSIS ---"])
    writer.writerow([
        "Asset ID", "Asset Name", "Sector", "Region", "Operational Status",
        "Capacity (%)", "Criticality (1-5)", "Backup Hours Max", "Backup Hours Left",
        "Repair Est (Hrs)", "Repair Cost ($k)", "Failure Cause / Cascading Reason", "Downstream Impact"
    ])

    for a in sim["assets"]:
        writer.writerow([
            a["id"],
            a["name"],
            a["sector"],
            a.get("region", region),
            a["status"].upper(),
            f"{a.get('operational_capacity', 100.0):.1f}%",
            a["criticality"],
            a.get("backup_cap_hours", 0),
            a.get("backup_hours_left", 0),
            a.get("repair_time_hrs", 4),
            a.get("repair_cost", 50),
            a.get("failure_reason") or "Nominal Operating Parameters",
            a.get("downstream_benefit", "General Public Supply")
        ])
    writer.writerow([])

    # 3. Prioritized Recovery Action Plan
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
            act["asset_id"],
            act["asset_name"],
            act["sector"],
            "FEASIBLE (SCHEDULED)" if act["is_feasible"] else "BLOCKED (CAPACITY REACHED)",
            act["restoration_score"],
            act["downstream_beneficiaries_count"],
            act["required_teams"],
            act["required_techs"],
            act["required_vehicles"],
            act["required_heavy"],
            act["required_pumps"],
            act["required_generators"],
            act["recommended_action"],
            act["priority_rationale"],
            act.get("blocked_reason") or "Resources Allocated"
        ])
    writer.writerow([])

    # 4. Strategy Comparison Table
    writer.writerow(["--- SECTION 3: RECOVERY STRATEGY TRADE-OFF COMPARISON ---"])
    writer.writerow(["Strategy Identifier", "Strategy Description", "Restored Assets", "Projected Resilience Gain", "Est Repair Time", "Est Cost"])
    for comp in (plan.get("strategy_comparisons") or []):
        writer.writerow([
            comp["strategy_id"],
            comp["strategy_name"],
            comp["restored_assets_count"],
            comp["projected_resilience_gain"],
            comp["estimated_repair_hours"],
            comp["estimated_cost_k"]
        ])

    csv_data = output.getvalue()
    filename = f"DIGITWIN_Assessment_Report_{region}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/report/html")
def export_report_html(
    scenario_id: str = Query("flood", description="Disaster scenario ID"),
    region: str = Query("bhimavaram", description="Region name"),
    time_hour: int = Query(0, description="Simulation hour")
):
    """
    Renders an executive print-ready HTML disaster assessment report
    suitable for immediate PDF export (Browser Print -> Save as PDF).
    """
    scenario = db_get_scenario(scenario_id)
    scenario_name = scenario["name"] if scenario else "Baseline Normal"
    disruptions = list(scenario["initial_disruptions"]) if scenario else []

    target_region = region.lower() if region and region.lower() != "all" else None
    assets = db_get_all_assets(region=target_region)
    edges = db_get_all_edges()

    asset_ids_in_scope = set(a["id"] for a in assets)
    scoped_edges = [
        e for e in edges
        if (e.get("from_asset_id") or e.get("from")) in asset_ids_in_scope and
           (e.get("to_asset_id") or e.get("to")) in asset_ids_in_scope
    ]

    engine = CascadeSimulationEngine(assets, scoped_edges)
    sim = engine.run_simulation(initial_disrupted_ids=disruptions, time_hour=time_hour)
    optimizer = RecoveryOptimizer(sim["assets"], engine)
    plan = optimizer.solve_recovery_plan()

    timestamp_str = datetime.utcnow().strftime("%d %B %Y, %H:%M UTC")

    # Generate rows
    asset_rows = "".join([
        f"""
        <tr class="{'bg-red-950/20 text-red-300' if a['status'] == 'disrupted' else ('bg-amber-950/20 text-amber-300' if a['status'] in ('at_risk', 'degraded') else 'text-slate-300')}">
            <td class="p-2 font-mono text-xs">{a['id']}</td>
            <td class="p-2 font-bold text-xs">{a['name']}</td>
            <td class="p-2 text-xs">{a['sector']}</td>
            <td class="p-2 text-xs font-semibold uppercase">{a['status']}</td>
            <td class="p-2 text-xs">{a.get('operational_capacity', 100.0):.0f}%</td>
            <td class="p-2 text-xs">{'★' * a['criticality']}</td>
            <td class="p-2 text-xs">{a.get('repair_time_hrs', 4)}h</td>
            <td class="p-2 text-xs">${a.get('repair_cost', 50)}k</td>
            <td class="p-2 text-xs">{a.get('failure_reason') or 'Nominal'}</td>
        </tr>
        """
        for a in sim["assets"]
    ])

    recovery_rows = "".join([
        f"""
        <tr class="{'bg-cyan-950/30' if act['priority_rank'] == 1 else ''}">
            <td class="p-2 font-mono font-bold text-cyan-400">#{act['priority_rank']}</td>
            <td class="p-2 font-semibold text-xs text-white">{act['asset_name']}</td>
            <td class="p-2 text-xs">{act['sector']}</td>
            <td class="p-2 text-xs font-mono font-bold">{act['restoration_score']}</td>
            <td class="p-2 text-xs text-emerald-400">+{act['downstream_beneficiaries_count']} nodes</td>
            <td class="p-2 text-xs font-bold { 'text-emerald-400' if act['is_feasible'] else 'text-rose-400' }">
                { 'FEASIBLE' if act['is_feasible'] else 'BLOCKED' }
            </td>
            <td class="p-2 text-xs text-slate-300">{act['recommended_action']}</td>
            <td class="p-2 text-xs text-slate-400">{act['priority_rationale']}</td>
        </tr>
        """
        for act in plan["actions"][:12]
    ])

    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>DIGITWIN Executive Assessment Report - {region.upper()}</title>
        <script src="https://cdn.tailwindcss.com"></script>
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
                    🖨️ Print / Save as PDF
                </button>
            </div>
        </div>

        <div class="p-4 rounded-xl bg-rose-950/30 border border-rose-800/50 text-xs text-rose-300">
            <strong>OFFICIAL EVALUATION DISCLAIMER:</strong> This application is an experimental decision-support prototype developed for technical demonstration. All infrastructure locations, failure cascades, and restoration rankings represent simulated mathematical scenarios and do not constitute official government data, forecasts, or operational emergency instructions.
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div class="p-3 rounded-lg bg-slate-900 border border-slate-800">
                <div class="text-[10px] text-slate-400 uppercase font-mono">Region</div>
                <div class="text-lg font-bold text-white capitalize">{region}</div>
            </div>
            <div class="p-3 rounded-lg bg-slate-900 border border-slate-800">
                <div class="text-[10px] text-slate-400 uppercase font-mono">Active Hazard</div>
                <div class="text-sm font-bold text-cyan-300 truncate">{scenario_name}</div>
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
            <h2 class="text-base font-bold text-white mb-2">1. Sector-Wise Critical Infrastructure Telemetry</h2>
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
            <h2 class="text-base font-bold text-white mb-2">2. Prioritized Recovery Action Plan (Google OR-Tools MIP Dispatch)</h2>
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
            <span>DIGITWIN Platform v1.0 • Andhra Pradesh Disaster Management Technical Prototype</span>
        </div>
    </body>
    </html>
    """
    return Response(content=html_content, media_type="text/html")
