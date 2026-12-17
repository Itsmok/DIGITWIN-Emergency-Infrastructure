"""
DIGITWIN: Database Session & SQLite Data Layer
Provides database initialization, schema migration, and repository helper methods.
Supports both direct SQLite queries and SQLAlchemy ORM Base compatibility.
"""

import sqlite3
import json
import os
from typing import List, Dict, Any, Optional
from app.config import settings

# Optional SQLAlchemy declarative base for reference ORM schemas; core queries use stdlib sqlite3.
try:
    from sqlalchemy.orm import declarative_base
    Base = declarative_base()
except Exception:
    declarative_base = None
    Base = None

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.getenv("SQLITE_DB_PATH", os.path.join(BASE_DIR, "digitwin.db"))

def get_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cur = conn.cursor()

    # Assets table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS assets (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        sector TEXT NOT NULL,
        lat REAL NOT NULL,
        lng REAL NOT NULL,
        region TEXT NOT NULL DEFAULT 'bhimavaram',
        status TEXT NOT NULL DEFAULT 'operational',
        operational_capacity REAL NOT NULL DEFAULT 100.0,
        criticality INTEGER NOT NULL DEFAULT 3,
        backup_cap_hours INTEGER NOT NULL DEFAULT 0,
        backup_hours_left INTEGER NOT NULL DEFAULT 0,
        repair_time_hrs INTEGER NOT NULL DEFAULT 4,
        repair_cost INTEGER NOT NULL DEFAULT 50,
        capacity TEXT NOT NULL,
        downstream_benefit TEXT NOT NULL,
        failure_reason TEXT
    )
    """)

    # Check and add columns if upgrading an existing database
    cur.execute("PRAGMA table_info(assets)")
    existing_cols = [row["name"] for row in cur.fetchall()]
    if "region" not in existing_cols:
        cur.execute("ALTER TABLE assets ADD COLUMN region TEXT NOT NULL DEFAULT 'bhimavaram'")
    if "operational_capacity" not in existing_cols:
        cur.execute("ALTER TABLE assets ADD COLUMN operational_capacity REAL NOT NULL DEFAULT 100.0")

    # Dependency edges table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS dependency_edges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_asset_id TEXT NOT NULL,
        to_asset_id TEXT NOT NULL,
        dependency_type TEXT NOT NULL,
        weight REAL NOT NULL DEFAULT 1.0
    )
    """)

    # Scenarios table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS scenarios (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT NOT NULL,
        initial_disruptions TEXT NOT NULL
    )
    """)

    # Simulation logs table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS simulation_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scenario_id TEXT NOT NULL,
        sim_time_hour INTEGER DEFAULT 0,
        resilience_score REAL NOT NULL,
        operational_count INTEGER NOT NULL,
        at_risk_count INTEGER NOT NULL,
        disrupted_count INTEGER NOT NULL,
        compute_time_ms REAL DEFAULT 0.0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()

# Database Helper Methods
def db_get_all_assets(sector: Optional[str] = None, region: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    query = "SELECT * FROM assets WHERE 1=1"
    params = []
    
    if sector and sector.upper() != "ALL":
        query += " AND sector = ?"
        params.append(sector.upper())
    
    if region and region.lower() != "all":
        query += " AND region = ?"
        params.append(region.lower())

    cur.execute(query, tuple(params))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

def db_get_asset(asset_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM assets WHERE id = ?", (asset_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def db_update_asset(
    asset_id: str,
    status: str,
    backup_hours_left: int,
    failure_reason: Optional[str],
    operational_capacity: Optional[float] = None
) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    
    if operational_capacity is None:
        if status == "operational":
            operational_capacity = 100.0
        elif status == "disrupted":
            operational_capacity = 0.0
        elif status == "at_risk":
            operational_capacity = 60.0
        else:
            operational_capacity = 50.0

    cur.execute("""
        UPDATE assets
        SET status = ?, backup_hours_left = ?, failure_reason = ?, operational_capacity = ?
        WHERE id = ?
    """, (status, backup_hours_left, failure_reason, operational_capacity, asset_id))
    conn.commit()
    conn.close()
    return db_get_asset(asset_id)

def db_get_all_edges() -> List[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT from_asset_id, to_asset_id, dependency_type, weight FROM dependency_edges")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

def db_get_all_scenarios() -> List[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM scenarios")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    for r in rows:
        try:
            r["initial_disruptions"] = json.loads(r["initial_disruptions"])
        except Exception:
            r["initial_disruptions"] = []
    return rows

def db_get_scenario(scenario_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM scenarios WHERE id = ?", (scenario_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    res = dict(row)
    try:
        res["initial_disruptions"] = json.loads(res["initial_disruptions"])
    except Exception:
        res["initial_disruptions"] = []
    return res

def db_seed_if_empty(assets: List[Dict[str, Any]], edges: List[Dict[str, Any]], scenarios: List[Dict[str, Any]]):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT count(*) as cnt FROM assets")
    if cur.fetchone()["cnt"] == 0:
        for a in assets:
            cur.execute("""
                INSERT OR REPLACE INTO assets 
                (id, name, sector, lat, lng, region, status, operational_capacity, criticality, backup_cap_hours, backup_hours_left, repair_time_hrs, repair_cost, capacity, downstream_benefit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                a["id"], a["name"], a["sector"], a["lat"], a["lng"],
                a.get("region", "bhimavaram"),
                a.get("status", "operational"),
                float(a.get("operational_capacity", 100.0)),
                a["criticality"], a.get("backup_cap_hours", 0), a.get("backup_hours_left", 0),
                a.get("repair_time_hrs", 4), a.get("repair_cost", 50),
                a.get("capacity", "Nominal"), a.get("downstream_benefit", "General Service")
            ))

    cur.execute("SELECT count(*) as cnt FROM dependency_edges")
    if cur.fetchone()["cnt"] == 0:
        for e in edges:
            from_id = e.get("from_asset_id") or e.get("from")
            to_id = e.get("to_asset_id") or e.get("to")
            dep_type = e.get("dependency_type") or e.get("type", "primary_feed")
            weight = e.get("weight", 1.0)
            if from_id and to_id:
                cur.execute("""
                    INSERT INTO dependency_edges (from_asset_id, to_asset_id, dependency_type, weight)
                    VALUES (?, ?, ?, ?)
                """, (from_id, to_id, dep_type, weight))

    cur.execute("SELECT count(*) as cnt FROM scenarios")
    if cur.fetchone()["cnt"] == 0:
        for s in scenarios:
            cur.execute("""
                INSERT OR REPLACE INTO scenarios (id, name, description, initial_disruptions)
                VALUES (?, ?, ?, ?)
            """, (s["id"], s["name"], s["description"], json.dumps(s["initial_disruptions"])))

    conn.commit()
    conn.close()
