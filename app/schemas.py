"""
DIGITWIN: Pydantic Validation & Serialization Schemas
Defines request and response schemas for Assets, Dependencies, Simulation, and Optimization.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

class AssetBase(BaseModel):
    id: str
    name: str
    sector: str
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    region: str = "bhimavaram"
    status: str = "operational"  # operational, degraded, at_risk, disrupted
    operational_capacity: float = Field(default=100.0, ge=0.0, le=100.0)
    criticality: int = Field(default=3, ge=1, le=5)
    backup_cap_hours: int = Field(default=0, ge=0)
    backup_hours_left: int = Field(default=0, ge=0)
    repair_time_hrs: int = Field(default=4, ge=1)
    repair_cost: int = Field(default=50, ge=0)
    capacity: str = "Emergency Facility"
    downstream_benefit: str = "Public Service"
    failure_reason: Optional[str] = None
    hazard_exposed: bool = False
    exposure_status: Optional[str] = None
    hazard_distance_m: Optional[float] = None
    damage_basis: Optional[str] = None

class AssetOut(AssetBase):
    model_config = ConfigDict(from_attributes=True)

class EdgeOut(BaseModel):
    from_asset_id: str
    to_asset_id: str
    dependency_type: str
    weight: float = 1.0
    service_class: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class ScenarioOut(BaseModel):
    id: str
    name: str
    description: str
    initial_disruptions: List[str]

class SimulationRequest(BaseModel):
    scenario_id: str = "flood"
    region: Optional[str] = "bhimavaram"
    time_hour: int = Field(default=0, ge=0, le=24)
    manual_fault_id: Optional[str] = None
    manual_fault_ids: Optional[List[str]] = None
    repaired_ids: Optional[List[str]] = None
    custom_incidents: Optional[List[AssetBase]] = None
    cyclone_severity: Optional[str] = "cat4"  # cat1, cat3, cat4
    surge_radius_km: Optional[float] = Field(default=12.0, ge=0.0, le=100.0)
    hazard_geojson: Optional[Dict[str, Any]] = None
    cyclone_center_lat: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    cyclone_center_lng: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    exposure_only: bool = False


class StepRequest(SimulationRequest):
    delta_hours: int = Field(default=1, ge=1, le=24)

class SimulationResponse(BaseModel):
    scenario_name: str
    region: str
    sim_time_hour: int
    resilience_score: float
    operational_count: int
    at_risk_count: int
    disrupted_count: int
    compute_time_ms: float
    iterations: Optional[int] = None
    converged: Optional[bool] = None
    assessment_mode: Optional[str] = None
    spatial_backend: Optional[str] = None
    exposed_count: Optional[int] = None
    exposed_asset_ids: Optional[List[str]] = None
    scientific_notice: Optional[str] = None
    assets: List[AssetOut]
    edges: List[EdgeOut]

class ResourceConfig(BaseModel):
    teams: int = Field(default=6, ge=0)
    techs: int = Field(default=12, ge=0)
    vehicles: int = Field(default=8, ge=0)
    heavy: int = Field(default=3, ge=0)
    pumps: int = Field(default=4, ge=0)
    generators: int = Field(default=4, ge=0)
    max_shift_hours: int = Field(default=24, ge=1)

class OptimizationAction(BaseModel):
    priority_rank: int
    asset_id: str
    asset_name: str
    sector: str
    region: str = "bhimavaram"
    recommended_action: str
    restoration_score: float
    downstream_beneficiaries_count: int
    downstream_services: List[str] = Field(default_factory=list)
    direct_lost_capacity_pct: Optional[float] = None
    repair_time_hrs: int
    repair_cost: int
    cost_efficiency_ratio: float
    scheduled_start_hr: Optional[int] = None
    scheduled_finish_hr: Optional[int] = None
    required_teams: int = 1
    required_techs: int = 1
    required_vehicles: int = 1
    required_heavy: int = 0
    required_pumps: int = 0
    required_generators: int = 0
    is_feasible: bool = True
    blocked_reason: Optional[str] = None
    priority_rationale: str = ""

class OptimizationResponse(BaseModel):
    total_actions_queued: int
    feasible_actions_count: int
    blocked_actions_count: int
    estimated_total_cost: int
    estimated_total_hours: int
    solver_engine: str
    active_strategy: str
    optimization_status: Optional[str] = None
    is_mathematically_optimal: Optional[bool] = None
    infeasibility_reasons: List[str] = Field(default_factory=list)
    baseline_resilience_pct: Optional[float] = None
    post_repair_resilience_pct: Optional[float] = None
    net_resilience_gain_pct: Optional[float] = None
    direct_resilience_gain_pct: Optional[float] = None
    indirect_resilience_gain_pct: Optional[float] = None
    indirectly_restored_services_count: Optional[int] = None
    allocated_resources: Dict[str, int]
    remaining_resources: Dict[str, int]
    actions: List[OptimizationAction]
    strategy_comparisons: Optional[List[Dict[str, Any]]] = None


class ParameterBoundInput(BaseModel):
    lower_pct: float = Field(default=-20.0, ge=-90.0, le=0.0)
    upper_pct: float = Field(default=20.0, ge=0.0, le=200.0)


class SensitivityRequest(BaseModel):
    scenario_id: str = "flood"
    region: str = "bhimavaram"
    time_hour: int = Field(default=0, ge=0, le=24)
    cyclone_severity: Optional[str] = "cat4"
    surge_radius_km: Optional[float] = Field(default=12.0, ge=0.5, le=100.0)
    hazard_geojson: Optional[Dict[str, Any]] = None
    cyclone_center_lat: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    cyclone_center_lng: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    manual_fault_ids: Optional[List[str]] = None
    repaired_ids: Optional[List[str]] = None
    custom_incidents: Optional[List[AssetBase]] = None
    exposure_only: bool = False
    strategy: str = "bottleneck_cascade"
    resources: Optional[ResourceConfig] = None
    selected_parameters: Optional[List[str]] = None
    lower_pct: float = Field(default=-20.0, ge=-90.0, le=0.0)
    upper_pct: float = Field(default=20.0, ge=0.0, le=200.0)
    parameter_bounds: Optional[Dict[str, ParameterBoundInput]] = None
    steps_per_parameter: int = Field(default=2, ge=2, le=5)
    ensemble_samples: int = Field(default=0, ge=0, le=50)
    random_seed: int = Field(default=42, ge=0, le=2147483647)


class SensitivityResponse(BaseModel):
    region: str
    scenario_id: str
    sim_time_hour: int
    active_strategy: str
    methodology_mode: str
    random_seed: Optional[int] = None
    ensemble_samples: int = 0
    total_scenarios_evaluated: int
    compute_time_ms: float
    envelope: Dict[str, Any]
    parameter_impacts: List[Dict[str, Any]]
    recommendation_robustness: Dict[str, Any]
    uncertainty_register: List[Dict[str, Any]]
    scientific_disclaimer: str
