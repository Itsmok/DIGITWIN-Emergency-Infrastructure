import sqlite3
import json
from typing import List, Dict, Any, Optional
from app.config import settings

DB_FILE = "digitwin.db"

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
        status TEXT NOT NULL DEFAULT 'operational',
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
def db_get_all_assets(sector: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    if sector and sector != "ALL":
        cur.execute("SELECT * FROM assets WHERE sector = ?", (sector,))
    else:
        cur.execute("SELECT * FROM assets")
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

def db_update_asset(asset_id: str, status: str, backup_hours_left: int, failure_reason: Optional[str]) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE assets
        SET status = ?, backup_hours_left = ?, failure_reason = ?
        WHERE id = ?
    """, (status, backup_hours_left, failure_reason, asset_id))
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
        r["initial_disruptions"] = json.loads(r["initial_disruptions"])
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
    res["initial_disruptions"] = json.loads(res["initial_disruptions"])
    return res

def db_seed_if_empty(assets: List[Dict[str, Any]], edges: List[Dict[str, Any]], scenarios: List[Dict[str, Any]]):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT count(*) as cnt FROM assets")
    if cur.fetchone()["cnt"] == 0:
        for a in assets:
            cur.execute("""
                INSERT OR REPLACE INTO assets 
                (id, name, sector, lat, lng, status, criticality, backup_cap_hours, backup_hours_left, repair_time_hrs, repair_cost, capacity, downstream_benefit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                a["id"], a["name"], a["sector"], a["lat"], a["lng"], a["status"],
                a["criticality"], a["backup_cap_hours"], a["backup_hours_left"],
                a["repair_time_hrs"], a["repair_cost"], a["capacity"], a["downstream_benefit"]
            ))

    cur.execute("SELECT count(*) as cnt FROM dependency_edges")
    if cur.fetchone()["cnt"] == 0:
        for e in edges:
            cur.execute("""
                INSERT INTO dependency_edges (from_asset_id, to_asset_id, dependency_type, weight)
                VALUES (?, ?, ?, ?)
            """, (e["from"], e["to"], e["type"], e.get("weight", 1.0)))

    cur.execute("SELECT count(*) as cnt FROM scenarios")
    if cur.fetchone()["cnt"] == 0:
        for s in scenarios:
            cur.execute("""
                INSERT OR REPLACE INTO scenarios (id, name, description, initial_disruptions)
                VALUES (?, ?, ?, ?)
            """, (s["id"], s["name"], s["description"], json.dumps(s["initial_disruptions"])))

    conn.commit()
    conn.close()
