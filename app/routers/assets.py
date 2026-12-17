"""
DIGITWIN: Assets REST API Router
Endpoints for asset inspection, regional filtering, and physical fault injection.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from typing import List, Optional
from app.core.security import get_client_ip, require_roles, resolve_principal
from app.database import db_get_all_assets, db_get_asset, db_update_asset, db_write_audit_log
from app.schemas import AssetOut

router = APIRouter(prefix="/assets", tags=["Assets"])

@router.get("", response_model=List[AssetOut])
def list_assets(
    sector: Optional[str] = Query(None, description="Filter by sector (PWR, WTR, MED, TEL, TRN)"),
    region: Optional[str] = Query(None, description="Filter by geographic region (bhimavaram, palakollu)"),
    principal: dict = Depends(resolve_principal),
):
    """Retrieves all municipal infrastructure assets, with optional sector and region filtering."""
    return db_get_all_assets(sector=sector, region=region)

@router.get("/{asset_id}", response_model=AssetOut)
def get_asset(asset_id: str, principal: dict = Depends(resolve_principal)):
    """Inspects telemetry, operational capacity, and backup fuel gauge of a single infrastructure node."""
    asset = db_get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset

@router.post("/{asset_id}/fault", response_model=AssetOut)
def toggle_manual_fault(
    asset_id: str,
    request: Request,
    principal: dict = Depends(require_roles("district_operator", "response_officer", "apsdma_admin", "system_admin")),
):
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
        action_detail = "Fault injected (disrupted)"
    else:
        updated = db_update_asset(
            asset_id,
            status="operational",
            backup_hours_left=asset["backup_cap_hours"],
            failure_reason=None,
            operational_capacity=100.0
        )
        action_detail = "Fault cleared (operational)"

    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="FAULT_INJECT",
        resource_type="asset",
        resource_id=asset_id,
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=action_detail,
    )
    return updated

@router.post("/{asset_id}/repair", response_model=AssetOut)
def repair_asset(
    asset_id: str,
    request: Request,
    principal: dict = Depends(require_roles("district_operator", "response_officer", "apsdma_admin", "system_admin")),
):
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
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="ASSET_REPAIR",
        resource_type="asset",
        resource_id=asset_id,
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details="Asset restored to operational baseline",
    )
    return updated
