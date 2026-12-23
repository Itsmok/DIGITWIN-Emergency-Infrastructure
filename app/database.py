"""
DIGITWIN: Dual-Backend Database Abstraction & Migration Layer
Supports:
- Institutional Pilot Backend: PostgreSQL 15+ with PostGIS 3.4+ (via psycopg, configured via DATABASE_URL)
- Development / Demo Backend: WAL-enabled SQLite3 (default local fallback when DATABASE_URL is sqlite://...)

Fails closed when DATABASE_URL selects PostgreSQL and psycopg or the database server is unavailable.
Maintains versioned schema tracking (schema_migrations), trigger-enforced append-only audit_logs,
JTI token revocation persistence, RBAC user storage, and GIS dataset provenance consistently across both modes.
"""

import json
import logging
import os
import sqlite3
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.config import settings

logger = logging.getLogger("digitwin.db")

try:
    from sqlalchemy.orm import declarative_base
    Base = declarative_base()
except Exception:
    declarative_base = None
    Base = None

try:
    import psycopg
    from psycopg.rows import dict_row
    PSYCOPG_AVAILABLE = True
except Exception:
    psycopg = None
    dict_row = None
    PSYCOPG_AVAILABLE = False

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.getenv("SQLITE_DB_PATH", os.path.join(BASE_DIR, "digitwin.db"))
MIGRATIONS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "migrations")

CURRENT_SCHEMA_VERSION = "001_postgis_schema"


class UnifiedCursor:
    """Normalizes positional parameter placeholders (? vs %s) across sqlite3 and psycopg cursors."""

    def __init__(self, raw_cursor: Any, is_pg: bool):
        self._cur = raw_cursor
        self._is_pg = is_pg

    def execute(self, sql: str, params: Sequence[Any] = ()) -> "UnifiedCursor":
        if params:
            query = sql.replace("?", "%s") if self._is_pg else sql
            self._cur.execute(query, tuple(params))
        else:
            # Pass raw unparameterized SQL without an empty tuple so psycopg does not scan '%' in DDL/triggers
            self._cur.execute(sql)
        return self

    def fetchone(self) -> Optional[Dict[str, Any]]:
        row = self._cur.fetchone()
        return dict(row) if row is not None else None

    def fetchall(self) -> List[Dict[str, Any]]:
        return [dict(r) for r in self._cur.fetchall()]


class UnifiedConnection:
    """Database connection wrapper providing uniform transaction commit/rollback and dict rows."""

    def __init__(self, raw_conn: Any, is_pg: bool):
        self.raw = raw_conn
        self.is_pg = is_pg

    def cursor(self) -> UnifiedCursor:
        return UnifiedCursor(self.raw.cursor(), self.is_pg)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> UnifiedCursor:
        cur = self.raw.cursor()
        if params:
            query = sql.replace("?", "%s") if self.is_pg else sql
            cur.execute(query, tuple(params))
        else:
            # Pass raw unparameterized SQL without an empty tuple so psycopg does not scan '%' in DDL/triggers
            cur.execute(sql)
        return UnifiedCursor(cur, self.is_pg)

    def commit(self) -> None:
        self.raw.commit()

    def rollback(self) -> None:
        self.raw.rollback()

    def close(self) -> None:
        self.raw.close()


def _active_database_url() -> str:
    return os.getenv("DATABASE_URL", settings.DATABASE_URL).strip()


def is_postgres_backend() -> bool:
    url = _active_database_url().lower()
    return url.startswith("postgresql://") or url.startswith("postgres://") or url.startswith("postgresql+psycopg://")


def get_connection() -> UnifiedConnection:
    """
    Opens a transactional connection to PostgreSQL/PostGIS or SQLite WAL depending on configuration.
    Fails closed if PostgreSQL is configured without psycopg or reachable database connectivity.
    """
    if is_postgres_backend():
        if not PSYCOPG_AVAILABLE or psycopg is None:
            raise RuntimeError("DATABASE_URL targets PostgreSQL/PostGIS, but 'psycopg' package is not installed.")
        raw_url = _active_database_url().replace("postgresql+psycopg://", "postgresql://", 1)
        conn = psycopg.connect(raw_url, row_factory=dict_row, connect_timeout=5)
        return UnifiedConnection(conn, is_pg=True)

    db_path = os.getenv("SQLITE_DB_PATH", DB_FILE)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
    except Exception:
        pass
    return UnifiedConnection(conn, is_pg=False)


def _init_postgres_schema(conn: UnifiedConnection) -> None:
    """Applies idempotent versioned PostGIS DDL migration scripts under an advisory lock for multi-worker safety."""
    migration_path = os.path.join(MIGRATIONS_DIR, "001_postgis_schema.sql")
    with open(migration_path, "r", encoding="utf-8") as fh:
        ddl = fh.read()
    conn.execute("SELECT pg_advisory_xact_lock(884201)")
    conn.execute(ddl)
    conn.commit()


def _init_sqlite_schema(conn: UnifiedConnection) -> None:
    """Initializes WAL-enabled SQLite schema with matching RBAC, revocation, GIS, and audit tables."""
    cur = conn.cursor()
    try:
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
    except Exception:
        pass

    cur.execute("""
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version TEXT PRIMARY KEY,
        description TEXT NOT NULL,
        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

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

    cur.execute("PRAGMA table_info(assets)")
    existing_cols = [row["name"] for row in cur.fetchall()]
    if "region" not in existing_cols:
        cur.execute("ALTER TABLE assets ADD COLUMN region TEXT NOT NULL DEFAULT 'bhimavaram'")
    if "operational_capacity" not in existing_cols:
        cur.execute("ALTER TABLE assets ADD COLUMN operational_capacity REAL NOT NULL DEFAULT 100.0")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS dependency_edges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_asset_id TEXT NOT NULL,
        to_asset_id TEXT NOT NULL,
        dependency_type TEXT NOT NULL,
        weight REAL NOT NULL DEFAULT 1.0
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS scenarios (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT NOT NULL,
        initial_disruptions TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS simulation_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scenario_id TEXT NOT NULL,
        region TEXT NOT NULL DEFAULT 'bhimavaram',
        sim_time_hour INTEGER DEFAULT 0,
        resilience_score REAL NOT NULL,
        operational_count INTEGER NOT NULL,
        at_risk_count INTEGER NOT NULL,
        disrupted_count INTEGER NOT NULL,
        compute_time_ms REAL DEFAULT 0.0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    cur.execute("PRAGMA table_info(simulation_logs)")
    sim_log_cols = [row["name"] for row in cur.fetchall()]
    if "region" not in sim_log_cols:
        cur.execute("ALTER TABLE simulation_logs ADD COLUMN region TEXT NOT NULL DEFAULT 'bhimavaram'")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'readonly_analyst',
        full_name TEXT NOT NULL DEFAULT '',
        district_scope TEXT NOT NULL DEFAULT 'all',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        actor_username TEXT NOT NULL,
        actor_role TEXT NOT NULL,
        action TEXT NOT NULL,
        resource_type TEXT NOT NULL,
        resource_id TEXT DEFAULT '',
        outcome TEXT NOT NULL DEFAULT 'SUCCESS',
        client_ip TEXT DEFAULT 'unknown',
        details TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS gis_datasets (
        id TEXT PRIMARY KEY,
        dataset_name TEXT NOT NULL,
        source_department TEXT NOT NULL,
        dataset_version TEXT NOT NULL,
        layer_type TEXT NOT NULL,
        crs TEXT NOT NULL DEFAULT 'EPSG:4326',
        feature_count INTEGER NOT NULL DEFAULT 0,
        validation_status TEXT NOT NULL DEFAULT 'VALIDATED',
        provenance_json TEXT NOT NULL DEFAULT '{}',
        created_by TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS imported_features (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        dataset_id TEXT NOT NULL,
        feature_id TEXT NOT NULL,
        name TEXT NOT NULL,
        layer_type TEXT NOT NULL,
        sector TEXT NOT NULL,
        district TEXT NOT NULL DEFAULT '',
        mandal TEXT NOT NULL DEFAULT '',
        geometry_type TEXT NOT NULL DEFAULT 'Point',
        lat REAL NOT NULL,
        lng REAL NOT NULL,
        geojson_geometry TEXT NOT NULL DEFAULT '{}',
        properties_json TEXT NOT NULL DEFAULT '{}',
        criticality INTEGER NOT NULL DEFAULT 3,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(dataset_id) REFERENCES gis_datasets(id) ON DELETE CASCADE
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS revoked_tokens (
        jti TEXT PRIMARY KEY,
        expires_at INTEGER NOT NULL,
        revoked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TRIGGER IF NOT EXISTS trg_audit_logs_no_update
    BEFORE UPDATE ON audit_logs
    BEGIN
        SELECT RAISE(ABORT, 'audit_logs is append-only: UPDATE forbidden');
    END;
    """)
    cur.execute("""
    CREATE TRIGGER IF NOT EXISTS trg_audit_logs_no_delete
    BEFORE DELETE ON audit_logs
    BEGIN
        SELECT RAISE(ABORT, 'audit_logs is append-only: DELETE forbidden');
    END;
    """)

    cur.execute(
        "INSERT OR IGNORE INTO schema_migrations (version, description) VALUES (?, ?)",
        (CURRENT_SCHEMA_VERSION, "Initial SQLite WAL parity schema with append-only audit_logs and revoked_tokens"),
    )
    conn.commit()


def init_db() -> None:
    conn = get_connection()
    try:
        if conn.is_pg:
            _init_postgres_schema(conn)
        else:
            _init_sqlite_schema(conn)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_get_all_assets(sector: Optional[str] = None, region: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        query = (
            "SELECT id, name, sector, lat, lng, region, status, operational_capacity, criticality, "
            "backup_cap_hours, backup_hours_left, repair_time_hrs, repair_cost, capacity, downstream_benefit, failure_reason "
            "FROM assets WHERE 1=1"
        )
        params: List[Any] = []
        if sector and sector.upper() != "ALL":
            query += " AND sector = ?"
            params.append(sector.upper())
        if region and region.lower() != "all":
            query += " AND region = ?"
            params.append(region.lower())
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def db_get_asset(asset_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT id, name, sector, lat, lng, region, status, operational_capacity, criticality, "
            "backup_cap_hours, backup_hours_left, repair_time_hrs, repair_cost, capacity, downstream_benefit, failure_reason "
            "FROM assets WHERE id = ?",
            (asset_id,),
        ).fetchone()
    finally:
        conn.close()


def db_update_asset(
    asset_id: str,
    status: str,
    backup_hours_left: int,
    failure_reason: Optional[str],
    operational_capacity: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    if operational_capacity is None:
        if status == "operational":
            operational_capacity = 100.0
        elif status == "disrupted":
            operational_capacity = 0.0
        elif status == "at_risk":
            operational_capacity = 60.0
        else:
            operational_capacity = 50.0

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE assets
            SET status = ?, backup_hours_left = ?, failure_reason = ?, operational_capacity = ?
            WHERE id = ?
            """,
            (status, max(0, int(backup_hours_left)), failure_reason, float(operational_capacity), asset_id),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return db_get_asset(asset_id)


def db_get_all_edges() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        return conn.execute("SELECT from_asset_id, to_asset_id, dependency_type, weight FROM dependency_edges").fetchall()
    finally:
        conn.close()


def db_get_all_scenarios() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM scenarios").fetchall()
        for r in rows:
            raw = r.get("initial_disruptions")
            if isinstance(raw, list):
                continue
            try:
                r["initial_disruptions"] = json.loads(raw or "[]")
            except Exception:
                r["initial_disruptions"] = []
        return rows
    finally:
        conn.close()


def db_get_scenario(scenario_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM scenarios WHERE id = ?", (scenario_id,)).fetchone()
        if not row:
            return None
        raw = row.get("initial_disruptions")
        if not isinstance(raw, list):
            try:
                row["initial_disruptions"] = json.loads(raw or "[]")
            except Exception:
                row["initial_disruptions"] = []
        return row
    finally:
        conn.close()


def db_seed_if_empty(assets: List[Dict[str, Any]], edges: List[Dict[str, Any]], scenarios: List[Dict[str, Any]]) -> None:
    conn = get_connection()
    try:
        cur = conn.cursor()
        if conn.is_pg:
            cur.execute("SELECT pg_advisory_xact_lock(884202)")
        asset_cnt = cur.execute("SELECT count(*) as cnt FROM assets").fetchone()["cnt"]
        if asset_cnt == 0:
            for a in assets:
                params = (
                    a["id"], a["name"], a["sector"], float(a["lat"]), float(a["lng"]),
                    a.get("region", "bhimavaram"),
                    a.get("status", "operational"),
                    float(a.get("operational_capacity", 100.0)),
                    int(a["criticality"]), int(a.get("backup_cap_hours", 0)), int(a.get("backup_hours_left", 0)),
                    int(a.get("repair_time_hrs", 4)), int(a.get("repair_cost", 50)),
                    a.get("capacity", "Nominal"), a.get("downstream_benefit", "General Service"),
                )
                if conn.is_pg:
                    cur.execute(
                        """
                        INSERT INTO assets
                        (id, name, sector, lat, lng, region, status, operational_capacity, criticality,
                         backup_cap_hours, backup_hours_left, repair_time_hrs, repair_cost, capacity, downstream_benefit, geom)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ST_SetSRID(ST_MakePoint(?, ?), 4326))
                        ON CONFLICT (id) DO NOTHING
                        """,
                        params + (float(a["lng"]), float(a["lat"])),
                    )
                else:
                    cur.execute(
                        """
                        INSERT OR REPLACE INTO assets
                        (id, name, sector, lat, lng, region, status, operational_capacity, criticality,
                         backup_cap_hours, backup_hours_left, repair_time_hrs, repair_cost, capacity, downstream_benefit)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        params,
                    )

        edge_cnt = cur.execute("SELECT count(*) as cnt FROM dependency_edges").fetchone()["cnt"]
        has_legacy_cycle = cur.execute(
            "SELECT count(*) as cnt FROM dependency_edges WHERE from_asset_id='trn-2' AND to_asset_id='trn-3'"
        ).fetchone()["cnt"] > 0
        if edge_cnt == 0 or has_legacy_cycle:
            if has_legacy_cycle:
                cur.execute("DELETE FROM dependency_edges")
            for e in edges:
                from_id = e.get("from_asset_id") or e.get("from")
                to_id = e.get("to_asset_id") or e.get("to")
                dep_type = e.get("dependency_type") or e.get("type", "primary_feed")
                weight = float(e.get("weight", 1.0))
                if from_id and to_id:
                    sql_edge = (
                        "INSERT INTO dependency_edges (from_asset_id, to_asset_id, dependency_type, weight) "
                        "VALUES (?, ?, ?, ?)" + (" ON CONFLICT DO NOTHING" if conn.is_pg else "")
                    )
                    cur.execute(sql_edge, (from_id, to_id, dep_type, weight))

        scen_cnt = cur.execute("SELECT count(*) as cnt FROM scenarios").fetchone()["cnt"]
        if scen_cnt == 0:
            for s in scenarios:
                if conn.is_pg:
                    cur.execute(
                        """
                        INSERT INTO scenarios (id, name, description, initial_disruptions)
                        VALUES (?, ?, ?, ?::jsonb)
                        ON CONFLICT (id) DO NOTHING
                        """,
                        (s["id"], s["name"], s["description"], json.dumps(s["initial_disruptions"])),
                    )
                else:
                    cur.execute(
                        "INSERT OR REPLACE INTO scenarios (id, name, description, initial_disruptions) VALUES (?, ?, ?, ?)",
                        (s["id"], s["name"], s["description"], json.dumps(s["initial_disruptions"])),
                    )

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_log_simulation_run(
    scenario_id: str,
    time_hour: int,
    resilience_score: float,
    operational_count: int,
    at_risk_count: int,
    disrupted_count: int,
    compute_time_ms: float,
    region: str = "bhimavaram",
) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO simulation_logs
            (scenario_id, region, sim_time_hour, resilience_score, operational_count, at_risk_count, disrupted_count, compute_time_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (scenario_id, (region or "bhimavaram").lower(), time_hour, resilience_score, operational_count, at_risk_count, disrupted_count, compute_time_ms),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_get_simulation_logs(limit: int = 20, region: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        query = "SELECT id, scenario_id, region, sim_time_hour, resilience_score, operational_count, at_risk_count, disrupted_count, compute_time_ms, created_at FROM simulation_logs WHERE 1=1"
        params: List[Any] = []
        if region:
            query += " AND region = ?"
            params.append(region.lower())
        query += " ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(200, int(limit))))
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def db_write_audit_log(
    actor_username: str,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: str = "",
    outcome: str = "SUCCESS",
    client_ip: str = "unknown",
    details: str = "",
) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO audit_logs
            (actor_username, actor_role, action, resource_type, resource_id, outcome, client_ip, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (actor_username, actor_role, action, resource_type, resource_id, outcome, client_ip, details[:500]),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_get_audit_logs(
    limit: int = 100,
    action: Optional[str] = None,
    actor: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        query = "SELECT * FROM audit_logs WHERE 1=1"
        params: List[Any] = []
        if action:
            query += " AND action = ?"
            params.append(action.upper())
        if actor:
            query += " AND actor_username = ?"
            params.append(actor)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(500, int(limit))))
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def db_get_user(username: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    finally:
        conn.close()


def db_upsert_user(
    username: str,
    password_hash: str,
    role: str,
    full_name: str = "",
    district_scope: str = "all",
    is_active: int = 1,
) -> Dict[str, Any]:
    conn = get_connection()
    try:
        active_val: Any = bool(is_active) if conn.is_pg else int(is_active)
        conn.execute(
            """
            INSERT INTO users (username, password_hash, role, full_name, district_scope, is_active)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                password_hash = excluded.password_hash,
                role = excluded.role,
                full_name = excluded.full_name,
                district_scope = excluded.district_scope,
                is_active = excluded.is_active
            """,
            (username, password_hash, role, full_name, district_scope, active_val),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    user = db_get_user(username)
    assert user is not None
    return {k: v for k, v in user.items() if k != "password_hash"}


def db_list_users() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT id, username, role, full_name, district_scope, is_active, created_at FROM users ORDER BY id ASC"
        ).fetchall()
    finally:
        conn.close()


def db_bootstrap_env_users(hash_fn) -> int:
    """Optionally imports initial users defined in DIGITWIN_BOOTSTRAP_USERS_JSON without hardcoding passwords in Git."""
    raw = settings.BOOTSTRAP_USERS_JSON
    if not raw:
        return 0
    try:
        entries = json.loads(raw)
    except Exception:
        return 0
    count = 0
    for item in entries:
        uname = str(item.get("username", "")).strip()
        pwd = str(item.get("password", ""))
        role = str(item.get("role", "readonly_analyst")).strip()
        if uname and len(pwd) >= 8:
            db_upsert_user(
                username=uname,
                password_hash=hash_fn(pwd),
                role=role,
                full_name=str(item.get("full_name", uname)),
                district_scope=str(item.get("district_scope", "all")),
            )
            count += 1
    return count


def db_save_gis_dataset(
    dataset_id: str,
    dataset_name: str,
    source_department: str,
    dataset_version: str,
    layer_type: str,
    crs: str,
    validation_status: str,
    provenance: Dict[str, Any],
    created_by: str,
    features: List[Dict[str, Any]],
) -> Dict[str, Any]:
    conn = get_connection()
    try:
        if conn.is_pg:
            conn.execute(
                """
                INSERT INTO gis_datasets
                (id, dataset_name, source_department, dataset_version, layer_type, crs, feature_count, validation_status, provenance_json, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?::jsonb, ?)
                ON CONFLICT (id) DO UPDATE SET
                    dataset_name = excluded.dataset_name,
                    source_department = excluded.source_department,
                    dataset_version = excluded.dataset_version,
                    layer_type = excluded.layer_type,
                    crs = excluded.crs,
                    feature_count = excluded.feature_count,
                    validation_status = excluded.validation_status,
                    provenance_json = excluded.provenance_json,
                    created_by = excluded.created_by
                """,
                (
                    dataset_id, dataset_name, source_department, dataset_version,
                    layer_type, crs, len(features), validation_status, json.dumps(provenance), created_by,
                ),
            )
        else:
            conn.execute(
                """
                INSERT OR REPLACE INTO gis_datasets
                (id, dataset_name, source_department, dataset_version, layer_type, crs, feature_count, validation_status, provenance_json, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_id, dataset_name, source_department, dataset_version,
                    layer_type, crs, len(features), validation_status, json.dumps(provenance), created_by,
                ),
            )

        conn.execute("DELETE FROM imported_features WHERE dataset_id = ?", (dataset_id,))
        for feat in features:
            raw_geom = feat.get("geojson_geometry", {})
            geom_json = json.dumps(raw_geom)
            props_json = json.dumps(feat.get("properties", {}))
            if conn.is_pg:
                has_geojson_coords = isinstance(raw_geom, dict) and bool(raw_geom.get("type")) and bool(raw_geom.get("coordinates"))
                if has_geojson_coords:
                    validity_row = conn.execute(
                        "SELECT ST_IsValid(ST_SetSRID(ST_GeomFromGeoJSON(?), 4326)) AS valid, "
                        "ST_Y(ST_PointOnSurface(ST_SetSRID(ST_GeomFromGeoJSON(?), 4326))) AS pos_lat, "
                        "ST_X(ST_PointOnSurface(ST_SetSRID(ST_GeomFromGeoJSON(?), 4326))) AS pos_lng",
                        (geom_json, geom_json, geom_json),
                    ).fetchone()
                    if not validity_row or not validity_row.get("valid"):
                        raise ValueError(f"PostGIS ST_IsValid rejected geometry for feature '{feat['feature_id']}'.")
                    rep_lat = round(float(validity_row["pos_lat"]), 6)
                    rep_lng = round(float(validity_row["pos_lng"]), 6)
                    conn.execute(
                        """
                        INSERT INTO imported_features
                        (dataset_id, feature_id, name, layer_type, sector, district, mandal, geometry_type,
                         lat, lng, geojson_geometry, geom, properties_json, criticality)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                                ST_SetSRID(ST_GeomFromGeoJSON(?), 4326), ?::jsonb, ?)
                        """,
                        (
                            dataset_id, feat["feature_id"], feat["name"], feat["layer_type"], feat["sector"],
                            feat.get("district", ""), feat.get("mandal", ""), feat.get("geometry_type", "Point"),
                            rep_lat, rep_lng, geom_json,
                            geom_json, props_json, int(feat.get("criticality", 3)),
                        ),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO imported_features
                        (dataset_id, feature_id, name, layer_type, sector, district, mandal, geometry_type,
                         lat, lng, geojson_geometry, geom, properties_json, criticality)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                                ST_SetSRID(ST_MakePoint(?, ?), 4326), ?::jsonb, ?)
                        """,
                        (
                            dataset_id, feat["feature_id"], feat["name"], feat["layer_type"], feat["sector"],
                            feat.get("district", ""), feat.get("mandal", ""), feat.get("geometry_type", "Point"),
                            float(feat["lat"]), float(feat["lng"]), geom_json,
                            float(feat["lng"]), float(feat["lat"]), props_json, int(feat.get("criticality", 3)),
                        ),
                    )
            else:
                conn.execute(
                    """
                    INSERT INTO imported_features
                    (dataset_id, feature_id, name, layer_type, sector, district, mandal, geometry_type,
                     lat, lng, geojson_geometry, properties_json, criticality)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        dataset_id, feat["feature_id"], feat["name"], feat["layer_type"], feat["sector"],
                        feat.get("district", ""), feat.get("mandal", ""), feat.get("geometry_type", "Point"),
                        float(feat["lat"]), float(feat["lng"]), geom_json, props_json, int(feat.get("criticality", 3)),
                    ),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {
        "id": dataset_id,
        "dataset_name": dataset_name,
        "source_department": source_department,
        "dataset_version": dataset_version,
        "layer_type": layer_type,
        "crs": crs,
        "feature_count": len(features),
        "validation_status": validation_status,
        "created_by": created_by,
    }


def db_list_gis_datasets() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM gis_datasets ORDER BY created_at DESC").fetchall()
        for item in rows:
            raw = item.pop("provenance_json", "{}")
            if isinstance(raw, dict):
                item["provenance"] = raw
            else:
                try:
                    item["provenance"] = json.loads(raw or "{}")
                except Exception:
                    item["provenance"] = {}
        return rows
    finally:
        conn.close()


def db_get_gis_dataset(dataset_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM gis_datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            return None
        raw = row.pop("provenance_json", "{}")
        if isinstance(raw, dict):
            row["provenance"] = raw
        else:
            try:
                row["provenance"] = json.loads(raw or "{}")
            except Exception:
                row["provenance"] = {}
        return row
    finally:
        conn.close()


def db_load_gis_workspace(
    dataset_ids: List[str],
    auto_infer_proximity_edges: bool = False,
    link_radius_km: float = 5.0,
) -> Dict[str, Any]:
    """Loads one or more GIS datasets and their features via SQLite or PostGIS spatial connection."""
    from app.core.gis_workspace import build_workspace_from_gis_datasets

    datasets = [db_get_gis_dataset(did) for did in dataset_ids]
    datasets = [d for d in datasets if d is not None]
    features: List[Dict[str, Any]] = []
    for d in datasets:
        features.extend(db_get_imported_features(dataset_id=d["id"]))

    if not is_postgres_backend():
        return build_workspace_from_gis_datasets(
            datasets=datasets,
            features=features,
            auto_infer_proximity_edges=auto_infer_proximity_edges,
            link_radius_km=link_radius_km,
            pg_conn=None,
        )

    conn = get_connection()
    try:
        return build_workspace_from_gis_datasets(
            datasets=datasets,
            features=features,
            auto_infer_proximity_edges=auto_infer_proximity_edges,
            link_radius_km=link_radius_km,
            pg_conn=conn,
        )
    finally:
        conn.close()


def db_get_imported_features(
    dataset_id: Optional[str] = None,
    layer_type: Optional[str] = None,
    district: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        query = (
            "SELECT id, dataset_id, feature_id, name, layer_type, sector, district, mandal, "
            "geometry_type, lat, lng, geojson_geometry, properties_json, criticality, created_at "
            "FROM imported_features WHERE 1=1"
        )
        params: List[Any] = []
        if dataset_id:
            query += " AND dataset_id = ?"
            params.append(dataset_id)
        if layer_type:
            query += " AND layer_type = ?"
            params.append(layer_type)
        if district:
            query += " AND LOWER(district) = ?"
            params.append(district.lower())
        rows = conn.execute(query, params).fetchall()
        for d in rows:
            g_raw = d.get("geojson_geometry") or "{}"
            d["geojson_geometry"] = g_raw if isinstance(g_raw, dict) else json.loads(g_raw)
            p_raw = d.pop("properties_json", "{}") or "{}"
            d["properties"] = p_raw if isinstance(p_raw, dict) else json.loads(p_raw)
        return rows
    finally:
        conn.close()


def db_get_health_diagnostics() -> Dict[str, Any]:
    conn = get_connection()
    try:
        assets_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM assets").fetchone()["cnt"]
        edges_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM dependency_edges").fetchone()["cnt"]
        audit_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM audit_logs").fetchone()["cnt"]
        gis_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM gis_datasets").fetchone()["cnt"]
        mig_row = conn.execute("SELECT version FROM schema_migrations ORDER BY applied_at DESC LIMIT 1").fetchone()
        schema_ver = mig_row["version"] if mig_row else "unknown"

        if conn.is_pg:
            pgis_row = conn.execute("SELECT PostGIS_Lib_Version() AS v").fetchone()
            return {
                "database_backend": "postgresql+postgis",
                "postgis_version": pgis_row["v"] if pgis_row else "unknown",
                "schema_version": schema_ver,
                "assets_seeded": assets_cnt,
                "edges_seeded": edges_cnt,
                "audit_events": audit_cnt,
                "gis_datasets": gis_cnt,
            }

        journal = conn.execute("PRAGMA journal_mode").fetchone()
        journal_val = next(iter(journal.values()), "unknown") if journal else "unknown"
        return {
            "database_backend": "sqlite3",
            "journal_mode": str(journal_val).lower(),
            "schema_version": schema_ver,
            "assets_seeded": assets_cnt,
            "edges_seeded": edges_cnt,
            "audit_events": audit_cnt,
            "gis_datasets": gis_cnt,
        }
    finally:
        conn.close()


def db_revoke_token(jti: str, expires_at: int) -> None:
    conn = get_connection()
    try:
        if conn.is_pg:
            conn.execute("DELETE FROM revoked_tokens WHERE expires_at < CAST(EXTRACT(EPOCH FROM NOW()) AS BIGINT)")
            conn.execute(
                "INSERT INTO revoked_tokens (jti, expires_at) VALUES (?, ?) ON CONFLICT (jti) DO NOTHING",
                (jti, int(expires_at)),
            )
        else:
            conn.execute("DELETE FROM revoked_tokens WHERE expires_at < strftime('%s', 'now')")
            conn.execute(
                "INSERT OR IGNORE INTO revoked_tokens (jti, expires_at) VALUES (?, ?)",
                (jti, int(expires_at)),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_is_token_revoked(jti: str) -> bool:
    if not jti:
        return False
    conn = get_connection()
    try:
        row = conn.execute("SELECT 1 AS hit FROM revoked_tokens WHERE jti = ?", (jti,)).fetchone()
        return row is not None
    finally:
        conn.close()


def db_evaluate_spatial_hazard(
    scenario_id: str,
    assets: List[Dict[str, Any]],
    region: Optional[str] = "bhimavaram",
    cyclone_severity: Optional[str] = "cat4",
    surge_radius_km: Optional[float] = 12.0,
    hazard_geojson: Optional[Dict[str, Any]] = None,
    cyclone_center_lat: Optional[float] = None,
    cyclone_center_lng: Optional[float] = None,
    exposure_only: bool = False,
) -> Dict[str, Any]:
    """Evaluates spatial hazard exposure via PostGIS SQL when active, else pure-Python WGS84 engine."""
    from app.core.spatial_hazard import resolve_spatial_hazard_exposure

    if not is_postgres_backend():
        return resolve_spatial_hazard_exposure(
            scenario_id=scenario_id,
            assets=assets,
            region=region,
            cyclone_severity=cyclone_severity,
            surge_radius_km=surge_radius_km,
            hazard_geojson=hazard_geojson,
            cyclone_center_lat=cyclone_center_lat,
            cyclone_center_lng=cyclone_center_lng,
            exposure_only=exposure_only,
            pg_conn=None,
        )

    conn = get_connection()
    try:
        return resolve_spatial_hazard_exposure(
            scenario_id=scenario_id,
            assets=assets,
            region=region,
            cyclone_severity=cyclone_severity,
            surge_radius_km=surge_radius_km,
            hazard_geojson=hazard_geojson,
            cyclone_center_lat=cyclone_center_lat,
            cyclone_center_lng=cyclone_center_lng,
            exposure_only=exposure_only,
            pg_conn=conn,
        )
    finally:
        conn.close()
