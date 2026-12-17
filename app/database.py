"""
DIGITWIN: Database Session & SQLite Data Layer
Provides WAL-enabled SQLite connection management, schema migrations,
RBAC user storage, trigger-enforced append-only audit logging, GIS dataset provenance,
and optional SQLAlchemy ORM Base compatibility.
"""

import json
import os
import sqlite3
from typing import Any, Dict, List, Optional

from app.config import settings

try:
    from sqlalchemy.orm import declarative_base
    Base = declarative_base()
except Exception:
    declarative_base = None
    Base = None

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.getenv("SQLITE_DB_PATH", os.path.join(BASE_DIR, "digitwin.db"))


def get_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
    except Exception:
        pass
    return conn


def init_db():
    conn = get_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
        except Exception:
            pass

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
            sim_time_hour INTEGER DEFAULT 0,
            resilience_score REAL NOT NULL,
            operational_count INTEGER NOT NULL,
            at_risk_count INTEGER NOT NULL,
            disrupted_count INTEGER NOT NULL,
            compute_time_ms REAL DEFAULT 0.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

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

        # Enforce append-only SQLite protection on audit_logs against SQL UPDATE/DELETE mutations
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

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_get_all_assets(sector: Optional[str] = None, region: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        query = "SELECT * FROM assets WHERE 1=1"
        params: List[Any] = []
        if sector and sector.upper() != "ALL":
            query += " AND sector = ?"
            params.append(sector.upper())
        if region and region.lower() != "all":
            query += " AND region = ?"
            params.append(region.lower())
        rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def db_get_asset(asset_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        return dict(row) if row else None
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
        rows = conn.execute("SELECT from_asset_id, to_asset_id, dependency_type, weight FROM dependency_edges").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def db_get_all_scenarios() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = [dict(r) for r in conn.execute("SELECT * FROM scenarios").fetchall()]
        for r in rows:
            try:
                r["initial_disruptions"] = json.loads(r["initial_disruptions"])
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
        res = dict(row)
        try:
            res["initial_disruptions"] = json.loads(res["initial_disruptions"])
        except Exception:
            res["initial_disruptions"] = []
        return res
    finally:
        conn.close()


def db_seed_if_empty(assets: List[Dict[str, Any]], edges: List[Dict[str, Any]], scenarios: List[Dict[str, Any]]):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT count(*) as cnt FROM assets")
        if cur.fetchone()["cnt"] == 0:
            for a in assets:
                cur.execute(
                    """
                    INSERT OR REPLACE INTO assets
                    (id, name, sector, lat, lng, region, status, operational_capacity, criticality, backup_cap_hours, backup_hours_left, repair_time_hrs, repair_cost, capacity, downstream_benefit)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        a["id"], a["name"], a["sector"], a["lat"], a["lng"],
                        a.get("region", "bhimavaram"),
                        a.get("status", "operational"),
                        float(a.get("operational_capacity", 100.0)),
                        a["criticality"], a.get("backup_cap_hours", 0), a.get("backup_hours_left", 0),
                        a.get("repair_time_hrs", 4), a.get("repair_cost", 50),
                        a.get("capacity", "Nominal"), a.get("downstream_benefit", "General Service"),
                    ),
                )

        cur.execute("SELECT count(*) as cnt FROM dependency_edges")
        edge_cnt = cur.fetchone()["cnt"]
        cur.execute("SELECT count(*) as cnt FROM dependency_edges WHERE from_asset_id='trn-2' AND to_asset_id='trn-3'")
        has_legacy_cycle = cur.fetchone()["cnt"] > 0
        if edge_cnt == 0 or has_legacy_cycle:
            if has_legacy_cycle:
                cur.execute("DELETE FROM dependency_edges")
            for e in edges:
                from_id = e.get("from_asset_id") or e.get("from")
                to_id = e.get("to_asset_id") or e.get("to")
                dep_type = e.get("dependency_type") or e.get("type", "primary_feed")
                weight = e.get("weight", 1.0)
                if from_id and to_id:
                    cur.execute(
                        "INSERT INTO dependency_edges (from_asset_id, to_asset_id, dependency_type, weight) VALUES (?, ?, ?, ?)",
                        (from_id, to_id, dep_type, weight),
                    )

        cur.execute("SELECT count(*) as cnt FROM scenarios")
        if cur.fetchone()["cnt"] == 0:
            for s in scenarios:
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
) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO simulation_logs
            (scenario_id, sim_time_hour, resilience_score, operational_count, at_risk_count, disrupted_count, compute_time_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (scenario_id, time_hour, resilience_score, operational_count, at_risk_count, disrupted_count, compute_time_ms),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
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
        rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def db_get_user(username: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None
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
            (username, password_hash, role, full_name, district_scope, is_active),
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
        rows = conn.execute(
            "SELECT id, username, role, full_name, district_scope, is_active, created_at FROM users ORDER BY id ASC"
        ).fetchall()
        return [dict(r) for r in rows]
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
        conn.execute(
            """
            INSERT OR REPLACE INTO gis_datasets
            (id, dataset_name, source_department, dataset_version, layer_type, crs, feature_count, validation_status, provenance_json, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dataset_id,
                dataset_name,
                source_department,
                dataset_version,
                layer_type,
                crs,
                len(features),
                validation_status,
                json.dumps(provenance),
                created_by,
            ),
        )
        conn.execute("DELETE FROM imported_features WHERE dataset_id = ?", (dataset_id,))
        for feat in features:
            conn.execute(
                """
                INSERT INTO imported_features
                (dataset_id, feature_id, name, layer_type, sector, district, mandal, geometry_type, lat, lng, geojson_geometry, properties_json, criticality)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_id,
                    feat["feature_id"],
                    feat["name"],
                    feat["layer_type"],
                    feat["sector"],
                    feat.get("district", ""),
                    feat.get("mandal", ""),
                    feat.get("geometry_type", "Point"),
                    feat["lat"],
                    feat["lng"],
                    json.dumps(feat.get("geojson_geometry", {})),
                    json.dumps(feat.get("properties", {})),
                    int(feat.get("criticality", 3)),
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
        result = []
        for r in rows:
            item = dict(r)
            try:
                item["provenance"] = json.loads(item.pop("provenance_json", "{}") or "{}")
            except Exception:
                item["provenance"] = {}
            result.append(item)
        return result
    finally:
        conn.close()


def db_get_imported_features(
    dataset_id: Optional[str] = None,
    layer_type: Optional[str] = None,
    district: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        query = "SELECT * FROM imported_features WHERE 1=1"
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
        rows = conn.execute(query, tuple(params)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["geojson_geometry"] = json.loads(d.get("geojson_geometry") or "{}")
            d["properties"] = json.loads(d.get("properties_json") or "{}")
            d.pop("properties_json", None)
            out.append(d)
        return out
    finally:
        conn.close()


def db_get_health_diagnostics() -> Dict[str, Any]:
    conn = get_connection()
    try:
        journal = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assets_cnt = conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
        edges_cnt = conn.execute("SELECT COUNT(*) FROM dependency_edges").fetchone()[0]
        audit_cnt = conn.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]
        gis_cnt = conn.execute("SELECT COUNT(*) FROM gis_datasets").fetchone()[0]
        return {
            "database_backend": "sqlite3",
            "journal_mode": str(journal).lower(),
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
        row = conn.execute("SELECT 1 FROM revoked_tokens WHERE jti = ?", (jti,)).fetchone()
        return row is not None
    finally:
        conn.close()
