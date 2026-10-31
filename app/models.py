"""
DIGITWIN: SQLAlchemy ORM Models
Defines relational entities for Assets, Dependency Edges, Scenarios, and Simulation History.
"""

from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Text
from app.database import Base

class Asset(Base):
    __tablename__ = "assets"

    id = Column(String(50), primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    sector = Column(String(10), nullable=False, index=True)  # PWR, WTR, MED, TEL, TRN
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    region = Column(String(50), default="bhimavaram", nullable=False, index=True)
    status = Column(String(30), default="operational", nullable=False)  # operational, degraded, at_risk, disrupted
    operational_capacity = Column(Float, default=100.0, nullable=False)  # 0.0 to 100.0%
    criticality = Column(Integer, default=3, nullable=False)  # 1 to 5
    backup_cap_hours = Column(Integer, default=0, nullable=False)
    backup_hours_left = Column(Integer, default=0, nullable=False)
    repair_time_hrs = Column(Integer, default=4, nullable=False)
    repair_cost = Column(Integer, default=50, nullable=False)
    capacity = Column(String(120), nullable=False)
    downstream_benefit = Column(String(200), nullable=False)
    failure_reason = Column(Text, nullable=True)

class DependencyEdge(Base):
    __tablename__ = "dependency_edges"

    id = Column(Integer, primary_key=True, autoincrement=True)
    from_asset_id = Column(String(50), nullable=False, index=True)
    to_asset_id = Column(String(50), nullable=False, index=True)
    dependency_type = Column(String(80), nullable=False)
    weight = Column(Float, default=1.0, nullable=False)

class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(String(50), primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=False)
    initial_disruptions = Column(Text, nullable=False)  # JSON encoded string

class SimulationLog(Base):
    __tablename__ = "simulation_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scenario_id = Column(String(50), nullable=False)
    sim_time_hour = Column(Integer, default=0)
    resilience_score = Column(Float, nullable=False)
    operational_count = Column(Integer, nullable=False)
    at_risk_count = Column(Integer, nullable=False)
    disrupted_count = Column(Integer, nullable=False)
    compute_time_ms = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
