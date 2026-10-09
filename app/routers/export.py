import io
import csv
from datetime import datetime
from fastapi import APIRouter, Response
from app.database import db_get_all_assets

router = APIRouter(prefix="/export", tags=["Export"])

@router.get("/report/csv")
def export_assets_csv():
    assets = db_get_all_assets()
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Asset ID", "Name", "Sector", "Status", "Criticality",
        "Backup Hours Max", "Backup Hours Left", "Repair Hours", "Repair Cost ($k)",
        "Capacity", "Downstream Impact", "Failure Reason"
    ])

    for a in assets:
        writer.writerow([
            a["id"], a["name"], a["sector"], a["status"], a["criticality"],
            a["backup_cap_hours"], a["backup_hours_left"], a["repair_time_hrs"], a["repair_cost"],
            a["capacity"], a["downstream_benefit"], a.get("failure_reason") or "None"
        ])

    csv_data = output.getvalue()
    filename = f"digi_twin_incident_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
