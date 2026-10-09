from fastapi import APIRouter, HTTPException
from typing import List, Optional
from app.database import db_get_all_assets, db_get_asset, db_update_asset
from app.schemas import AssetOut

router = APIRouter(prefix="/assets", tags=["Assets"])

@router.get("", response_model=List[AssetOut])
def list_assets(sector: Optional[str] = None):
    return db_get_all_assets(sector=sector)

@router.get("/{asset_id}", response_model=AssetOut)
def get_asset(asset_id: str):
    asset = db_get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset

@router.post("/{asset_id}/fault", response_model=AssetOut)
def toggle_manual_fault(asset_id: str):
    asset = db_get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    if asset["status"] == "operational":
        updated = db_update_asset(asset_id, status="disrupted", backup_hours_left=0, failure_reason="Manual Operator Fault Injection")
    else:
        updated = db_update_asset(asset_id, status="operational", backup_hours_left=asset["backup_cap_hours"], failure_reason=None)

    return updated

@router.post("/{asset_id}/repair", response_model=AssetOut)
def repair_asset(asset_id: str):
    asset = db_get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    updated = db_update_asset(asset_id, status="operational", backup_hours_left=asset["backup_cap_hours"], failure_reason=None)
    return updated
