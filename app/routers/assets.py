"""
DIGITWIN: Assets REST API Router
Endpoints for asset inspection, regional filtering, and physical fault injection.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from app.database import db_get_all_assets, db_get_asset, db_update_asset
from app.schemas import AssetOut

router = APIRouter(prefix="/assets", tags=["Assets"])

@router.get("", response_model=List[AssetOut])
def list_assets(
    sector: Optional[str] = Query(None, description="Filter by sector (PWR, WTR, MED, TEL, TRN)"),
    region: Optional[str] = Query(None, description="Filter by geographic region (bhimavaram, palakollu)")
):
    """Retrieves all municipal infrastructure assets, with optional sector and region filtering."""
    return db_get_all_assets(sector=sector, region=region)

@router.get("/{asset_id}", response_model=AssetOut)
def get_asset(asset_id: str):
    """Inspects telemetry, operational capacity, and backup fuel gauge of a single infrastructure node."""
    asset = db_get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset

@router.post("/{asset_id}/fault", response_model=AssetOut)
def toggle_manual_fault(asset_id: str):
    """Toggles manual tabletop physical fault injection on an infrastructure node."""
    asset = db_get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    if asset["status"] == "operational":
        updated = db_update_asset(
            asset_id,
            status="disrupted",
            backup_hours_left=0,
            failure_reason="Manual Operator Fault Injection",
            operational_capacity=0.0
        )
    else:
        updated = db_update_asset(
            asset_id,
            status="operational",
            backup_hours_left=asset["backup_cap_hours"],
            failure_reason=None,
            operational_capacity=100.0
        )

    return updated

@router.post("/{asset_id}/repair", response_model=AssetOut)
def repair_asset(asset_id: str):
    """Simulates physical repair and restoration of an infrastructure node to 100% nominal operation."""
    asset = db_get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    updated = db_update_asset(
        asset_id,
        status="operational",
        backup_hours_left=asset["backup_cap_hours"],
        failure_reason=None,
        operational_capacity=100.0
    )
    return updated
