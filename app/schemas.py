from typing import List, Optional
from pydantic import BaseModel, Field

class AssetBase(BaseModel):
    id: str
    name: str
    sector: str
    lat: float
    lng: float
    status: str = "operational"
    criticality: int = Field(ge=1, le=5)
    backup_cap_hours: int = 0
    backup_hours_left: int = 0
    repair_time_hrs: int = 4
    repair_cost: int = 50
    capacity: str
    downstream_benefit: str
    failure_reason: Optional[str] = None

class AssetOut(AssetBase):
    class Config:
        from_attributes = True

class EdgeOut(BaseModel):
    from_asset_id: str
    to_asset_id: str
    dependency_type: str
    weight: float = 1.0

    class Config:
        from_attributes = True

class ScenarioOut(BaseModel):
    id: str
    name: str
    description: str
    initial_disruptions: List[str]

class SimulationRequest(BaseModel):
    scenario_id: str
    time_hour: int = 0
    manual_fault_id: Optional[str] = None
    manual_fault_ids: Optional[List[str]] = None
    repaired_ids: Optional[List[str]] = None

class SimulationResponse(BaseModel):
    scenario_name: str
    sim_time_hour: int
    resilience_score: float
    operational_count: int
    at_risk_count: int
    disrupted_count: int
    compute_time_ms: float
    assets: List[AssetOut]
    edges: List[EdgeOut]

class OptimizationAction(BaseModel):
    priority_rank: int
    asset_id: str
    asset_name: str
    sector: str
    recommended_action: str
    restoration_score: float
    downstream_beneficiaries_count: int
    repair_time_hrs: int
    repair_cost: int
    cost_efficiency_ratio: float

class OptimizationResponse(BaseModel):
    total_actions_queued: int
    estimated_total_cost: int
    estimated_total_hours: int
    actions: List[OptimizationAction]
