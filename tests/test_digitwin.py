"""
DIGITWIN: Automated Technical Validation Test Suite
Tests GIS spatial filtering, NetworkX cascading failure propagation,
Google OR-Tools recovery optimization constraints, and FastAPI REST endpoints.
"""

import pytest
import sys
import os

# Ensure project root is in python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import init_db, db_seed_if_empty, db_get_all_assets, db_get_all_edges, db_get_all_scenarios
from app.seed_data import SEED_ASSETS, SEED_EDGES, SEED_SCENARIOS
from app.core.graph_engine import CascadeSimulationEngine
from app.core.optimizer import RecoveryOptimizer

@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Initializes and seeds the database before tests run."""
    init_db()
    db_seed_if_empty(SEED_ASSETS, SEED_EDGES, SEED_SCENARIOS)

def test_gis_asset_coordinates_and_count():
    """Validates that all 22 Bhimavaram assets and Palakollu demo assets exist with valid coordinates."""
    bhimavaram_assets = db_get_all_assets(region="bhimavaram")
    assert len(bhimavaram_assets) == 22, f"Expected exactly 22 Bhimavaram assets, found {len(bhimavaram_assets)}"

    palakollu_assets = db_get_all_assets(region="palakollu")
    assert len(palakollu_assets) >= 5, f"Expected at least 5 Palakollu assets, found {len(palakollu_assets)}"

    for asset in bhimavaram_assets:
        assert isinstance(asset["lat"], float) and -90 <= asset["lat"] <= 90, f"Invalid lat for {asset['id']}"
        assert isinstance(asset["lng"], float) and -180 <= asset["lng"] <= 180, f"Invalid lng for {asset['id']}"
        # Verify within Bhimavaram geographical bounding box (16.45 to 16.65 N, 81.40 to 81.60 E)
        assert 16.45 <= asset["lat"] <= 16.65, f"Asset {asset['id']} lat {asset['lat']} outside Bhimavaram bbox"
        assert 81.40 <= asset["lng"] <= 81.60, f"Asset {asset['id']} lng {asset['lng']} outside Bhimavaram bbox"
        assert asset["region"] == "bhimavaram"
        assert asset["sector"] in ("PWR", "WTR", "MED", "TEL", "TRN")

    for asset in palakollu_assets:
        assert isinstance(asset["lat"], float) and -90 <= asset["lat"] <= 90
        assert isinstance(asset["lng"], float) and -180 <= asset["lng"] <= 180
        # Verify within Palakollu geographical bounding box (16.50 to 16.56 N, 81.70 to 81.76 E)
        assert 16.50 <= asset["lat"] <= 16.56, f"Palakollu asset {asset['id']} lat out of bounds"
        assert 81.70 <= asset["lng"] <= 81.76, f"Palakollu asset {asset['id']} lng out of bounds"
        assert asset["region"] == "palakollu"

def test_regional_filtering_isolation():
    """Ensures selecting Palakollu never returns Bhimavaram assets and vice-versa."""
    b_assets = db_get_all_assets(region="bhimavaram")
    p_assets = db_get_all_assets(region="palakollu")

    b_ids = set(a["id"] for a in b_assets)
    p_ids = set(a["id"] for a in p_assets)

    assert len(b_ids.intersection(p_ids)) == 0, "Asset IDs bleed across regions!"

def test_flood_scenario_cascade_propagation():
    """Validates that a flood scenario knocks out primary feeders and causes downstream cascades."""
    assets = db_get_all_assets(region="bhimavaram")
    edges = db_get_all_edges()
    engine = CascadeSimulationEngine(assets, edges)

    # Initial shock at T=0: pwr-1, wtr-1, wtr-5
    res_t0 = engine.run_simulation(initial_disrupted_ids=["pwr-1", "wtr-1", "wtr-5"], time_hour=0)
    assert res_t0["disrupted_count"] >= 3, "Initial shocks not counted as disrupted"
    assert res_t0["resilience_score"] < 100.0, "Resilience must drop below 100% on flood"

    # Step to T+4h: backup generators deplete
    res_t4 = engine.run_simulation(initial_disrupted_ids=["pwr-1", "wtr-1", "wtr-5"], time_hour=4)
    assert res_t4["disrupted_count"] > res_t0["disrupted_count"], "Cascading failures must increase as backup exhausts"
    assert res_t4["resilience_score"] < res_t0["resilience_score"], "Resilience must degrade over time"

def test_simulation_reset_restores_baseline():
    """Validates that running baseline normal restores 100% resilience and 0 disruptions."""
    assets = db_get_all_assets(region="bhimavaram")
    edges = db_get_all_edges()
    engine = CascadeSimulationEngine(assets, edges)

    res = engine.run_simulation(initial_disrupted_ids=[], time_hour=0)
    assert res["resilience_score"] == 100.0, f"Expected 100.0% resilience on normal, got {res['resilience_score']}"
    assert res["disrupted_count"] == 0, f"Expected 0 disrupted, got {res['disrupted_count']}"
    assert res["at_risk_count"] == 0, f"Expected 0 at-risk, got {res['at_risk_count']}"
    assert res["operational_count"] == 22, f"Expected 22 operational, got {res['operational_count']}"

def test_recovery_optimizer_resource_constraints():
    """Validates that recovery optimization NEVER allocates more resources than available."""
    assets = db_get_all_assets(region="bhimavaram")
    edges = db_get_all_edges()
    engine = CascadeSimulationEngine(assets, edges)

    # Simulate severe outage
    sim = engine.run_simulation(initial_disrupted_ids=["pwr-1", "pwr-2", "wtr-1"], time_hour=2)
    optimizer = RecoveryOptimizer(sim["assets"], engine)

    resources = {
        "teams": 2,
        "techs": 4,
        "vehicles": 3,
        "heavy": 1,
        "pumps": 1,
        "generators": 1,
        "max_shift_hours": 12
    }

    plan = optimizer.solve_recovery_plan(resources=resources, strategy="bottleneck_cascade")
    allocated = plan["allocated_resources"]

    for res_name, limit in resources.items():
        if res_name != "max_shift_hours":
            assert allocated[res_name] <= limit, f"Allocated {res_name} ({allocated[res_name]}) exceeded limit ({limit})!"

    assert plan["total_actions_queued"] > 0
    assert plan["feasible_actions_count"] <= len(plan["actions"])
    assert len(plan["strategy_comparisons"]) == 4

def test_cyclone_scenario_and_bridge_access():
    """Validates that coastal cyclone scenario correctly models wind and arterial blockage impacts."""
    assets = db_get_all_assets(region="bhimavaram")
    edges = db_get_all_edges()
    engine = CascadeSimulationEngine(assets, edges)

    # Cyclone knocks out Substation Beta (pwr-2), Fiber (tel-1), Bridge (trn-3)
    res = engine.run_simulation(initial_disrupted_ids=["pwr-2", "tel-1", "trn-3"], time_hour=1)
    status_by_id = {a["id"]: a["status"] for a in res["assets"]}

    assert status_by_id["pwr-2"] == "disrupted"
    assert status_by_id["tel-1"] == "disrupted"
    assert status_by_id["trn-3"] == "disrupted"
    # Dependent hospital should be at-risk on backup generator
    assert status_by_id["med-1"] in ("at_risk", "degraded", "disrupted")

def test_fastapi_rest_endpoints():
    """Validates FastAPI API routes with TestClient."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    # Health check
    res_health = client.get("/api/health")
    assert res_health.status_code == 200
    assert res_health.json()["status"] == "healthy"

    # List assets
    res_assets = client.get("/api/v1/assets?region=bhimavaram")
    assert res_assets.status_code == 200
    assert len(res_assets.json()) == 22

    # Scenarios list
    res_scenarios = client.get("/api/v1/simulation/scenarios")
    assert res_scenarios.status_code == 200
    assert len(res_scenarios.json()) >= 4

    # Run simulation
    res_sim = client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "time_hour": 1, "region": "bhimavaram"})
    assert res_sim.status_code == 200
    data = res_sim.json()
    assert "resilience_score" in data
    assert data["resilience_score"] < 100.0

    # Solve optimizer
    res_opt = client.post("/api/v1/optimizer/solve?scenario_id=flood&region=bhimavaram&teams=4")
    assert res_opt.status_code == 200
    opt_data = res_opt.json()
    assert "actions" in opt_data

    # Export CSV
    res_csv = client.get("/api/v1/export/report/csv?scenario_id=flood&region=bhimavaram")
    assert res_csv.status_code == 200
    assert "text/csv" in res_csv.headers["content-type"]
    assert "DIGITWIN" in res_csv.text


def test_palakollu_scenarios_and_empty_region():
    """Validates Palakollu 10-asset scenarios and empty Kaza diagnostic state."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    res_pk_assets = client.get("/api/v1/assets?region=palakollu")
    assert res_pk_assets.status_code == 200
    assert len(res_pk_assets.json()) == 10

    for sc_id in ("flood", "cyclone", "grid_trip"):
        res_sim = client.post("/api/v1/simulation/run", json={
            "scenario_id": sc_id,
            "time_hour": 4,
            "region": "palakollu"
        })
        assert res_sim.status_code == 200
        data = res_sim.json()
        assert data["disrupted_count"] > 0, f"Expected disruptions in Palakollu for {sc_id}"
        assert data["resilience_score"] < 100.0

    res_empty = client.post("/api/v1/simulation/run", json={
        "scenario_id": "flood",
        "time_hour": 0,
        "region": "empty"
    })
    assert res_empty.status_code == 200
    assert res_empty.json()["resilience_score"] == 0.0
    assert len(res_empty.json()["assets"]) == 0


def test_simulation_step_and_reset_endpoints():
    """Validates /api/v1/simulation/step (+1h clamping) and /reset baseline restoration."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    res_step = client.post("/api/v1/simulation/step", json={
        "scenario_id": "cyclone",
        "time_hour": 2,
        "delta_hours": 1,
        "region": "bhimavaram",
        "cyclone_severity": "cat4",
        "surge_radius_km": 22
    })
    assert res_step.status_code == 200
    step_data = res_step.json()
    assert step_data["sim_time_hour"] == 3
    assert step_data["resilience_score"] < 100.0

    res_reset = client.post("/api/v1/simulation/reset", json={
        "scenario_id": "cyclone",
        "time_hour": 12,
        "region": "bhimavaram"
    })
    assert res_reset.status_code == 200
    assert res_reset.json()["sim_time_hour"] == 0


def test_bridge_precedence_and_strategy_comparison():
    """Validates bridge access precedence and dynamic 4-strategy comparison outputs."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    res_opt = client.post(
        "/api/v1/optimizer/solve?scenario_id=flood&region=bhimavaram&time_hour=2&teams=4&techs=10&vehicles=4&heavy=2&pumps=2&generators=2&max_shift_hours=8&strategy=bottleneck_cascade"
    )
    assert res_opt.status_code == 200
    opt_data = res_opt.json()
    assert opt_data["allocated_resources"]["teams"] <= 4
    assert opt_data["allocated_resources"]["vehicles"] <= 4
    assert len(opt_data["strategy_comparisons"]) == 4

    res_cmp = client.post(
        "/api/v1/optimizer/compare?scenario_id=cyclone&region=bhimavaram&time_hour=2&teams=3&techs=8&vehicles=3&heavy=1&pumps=2&generators=1&max_shift_hours=8"
    )
    assert res_cmp.status_code == 200
    cmp_body = res_cmp.json()
    assert "solver_engine" in cmp_body
    comparisons = cmp_body["strategy_comparisons"]
    assert len(comparisons) == 4
    strategy_names = {c["strategy_name"] for c in comparisons}
    assert len(strategy_names) == 4


def test_export_html_and_csv_sanitization():
    """Validates printable HTML report output and local vendor script usage."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    res_html = client.get("/api/v1/export/report/html?scenario_id=cyclone&region=palakollu&time_hour=2")
    assert res_html.status_code == 200
    assert "text/html" in res_html.headers["content-type"]
    assert "/vendor/tailwind.min.js" in res_html.text
    assert "experimental decision-support prototype" in res_html.text.lower()


def test_topology_integrity_and_cycle_safety():
    """Verifies seeded DAG topology per region and safe termination if a cycle exists."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    for reg in ("bhimavaram", "palakollu"):
        res = client.get(f"/api/v1/simulation/validate-topology?region={reg}")
        assert res.status_code == 200
        body = res.json()
        assert body["is_dag"] is True
        assert body["cycle_count"] == 0
        assert body["isolated_nodes"] == []
        assert body["invalid_coordinate_ids"] == []
        assert body["cross_region_edges"] == []

    cyclic_assets = [
        {"id": "c-1", "name": "Node 1", "sector": "PWR", "lat": 16.5, "lng": 81.5, "region": "test", "criticality": 4, "backup_cap_hours": 0},
        {"id": "c-2", "name": "Node 2", "sector": "WTR", "lat": 16.51, "lng": 81.51, "region": "test", "criticality": 3, "backup_cap_hours": 0},
    ]
    cyclic_edges = [
        {"from_asset_id": "c-1", "to_asset_id": "c-2", "dependency_type": "primary_feed", "weight": 1.0},
        {"from_asset_id": "c-2", "to_asset_id": "c-1", "dependency_type": "primary_feed", "weight": 1.0},
    ]
    engine = CascadeSimulationEngine(cyclic_assets, cyclic_edges)
    integrity = engine.validate_graph_integrity()
    assert integrity["is_dag"] is False
    out = engine.run_simulation(["c-1"], time_hour=0)
    assert out["disrupted_count"] == 2
    assert 0.0 <= out["resilience_score"] <= 100.0


def test_simulation_determinism_and_independent_resilience_math():
    """Validates reproducible outputs and cross-checks resilience formula independently."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    payload = {"scenario_id": "cyclone", "region": "bhimavaram", "time_hour": 3, "cyclone_severity": "cat4", "surge_radius_km": 12}
    r1 = client.post("/api/v1/simulation/run", json=payload).json()
    r2 = client.post("/api/v1/simulation/run", json=payload).json()
    assert r1["resilience_score"] == r2["resilience_score"]
    assert [(a["id"], a["status"], a["operational_capacity"]) for a in r1["assets"]] == [
        (a["id"], a["status"], a["operational_capacity"]) for a in r2["assets"]
    ]

    total_w = sum(a["criticality"] for a in r1["assets"])
    weighted_h = sum(a["criticality"] * (a["operational_capacity"] / 100.0) for a in r1["assets"])
    expected_res = round((weighted_h / total_w) * 100.0, 1)
    assert r1["resilience_score"] == expected_res


def test_invalid_inputs_and_infeasible_optimizer():
    """Verifies validation errors on bad strategy/coords/time and 0-resource optimizer feasibility."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    bad_time = client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "time_hour": 99, "region": "bhimavaram"})
    assert bad_time.status_code == 422

    bad_strat = client.post("/api/v1/optimizer/solve?scenario_id=flood&region=bhimavaram&strategy=invalid_mode")
    assert bad_strat.status_code == 422

    zero_teams = client.post("/api/v1/optimizer/solve?scenario_id=flood&region=bhimavaram&teams=0")
    assert zero_teams.status_code == 200
    body = zero_teams.json()
    assert body["feasible_actions_count"] == 0
    assert body["allocated_resources"]["teams"] == 0


def test_multi_session_isolation_custom_incidents():
    """Verifies session A custom field incidents do not leak into session B requests."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    res_a = client.post("/api/v1/simulation/run", json={
        "scenario_id": "normal",
        "region": "bhimavaram",
        "time_hour": 0,
        "custom_incidents": [{
            "id": "inc-sess-a",
            "name": "[INCIDENT] Test Feeder",
            "sector": "PWR",
            "lat": 16.54,
            "lng": 81.52,
            "region": "bhimavaram",
            "criticality": 4,
            "backup_cap_hours": 0,
            "repair_time_hrs": 4,
            "repair_cost": 40,
            "capacity": "Emergency",
            "downstream_benefit": "Zone A",
        }],
        "manual_fault_ids": ["inc-sess-a"],
    })
    assert res_a.status_code == 200
    assert any(a["id"] == "inc-sess-a" for a in res_a.json()["assets"])

    res_b = client.post("/api/v1/simulation/run", json={"scenario_id": "normal", "region": "bhimavaram", "time_hour": 0})
    assert res_b.status_code == 200
    assert len(res_b.json()["assets"]) == 22
    assert all(a["id"] != "inc-sess-a" for a in res_b.json()["assets"])


def test_security_rbac_tokens_headers_and_audit_logs():
    """Validates PBKDF2 auth, signed tokens, backend RBAC blocks, security headers, and audit logs."""
    from fastapi.testclient import TestClient
    from app.config import settings
    from app.core.security import create_access_token, hash_password, verify_password
    from app.database import db_upsert_user
    from main import app

    pwd_hash = hash_password("StrongGovtPass!2026")
    assert verify_password("StrongGovtPass!2026", pwd_hash) is True
    assert verify_password("WrongPass!", pwd_hash) is False
    db_upsert_user("qa_admin", pwd_hash, "apsdma_admin", "QA APSDMA Admin", "all")

    client = TestClient(app)
    # 1. Security headers always set
    h = client.get("/api/health")
    assert h.headers["x-content-type-options"] == "nosniff"
    assert h.headers["x-frame-options"] == "DENY"

    # 2. Login issues valid token and logs audit event
    login_res = client.post("/api/v1/auth/login", json={"username": "qa_admin", "password": "StrongGovtPass!2026"})
    assert login_res.status_code == 200
    admin_token = login_res.json()["access_token"]

    # 3. Readonly analyst cannot inject fault, repair asset, import GIS, or read audit logs
    ro_token = create_access_token("qa_reader", "readonly_analyst")
    assert client.post("/api/v1/assets/pwr-4/fault", headers={"Authorization": f"Bearer {ro_token}"}).status_code == 403
    assert client.post("/api/v1/assets/pwr-4/repair", headers={"Authorization": f"Bearer {ro_token}"}).status_code == 403
    assert client.get("/api/v1/audit/logs", headers={"Authorization": f"Bearer {ro_token}"}).status_code == 403

    # 4. Tampered token rejected cleanly with 401
    assert client.get("/api/v1/assets", headers={"Authorization": "Bearer forged.token.sig"}).status_code == 401

    # 5. Strict mode enforces auth and disables demo tokens
    old_mode = settings.AUTH_MODE
    try:
        settings.AUTH_MODE = "strict"
        assert client.get("/api/v1/assets").status_code == 401
        assert client.post("/api/v1/auth/demo-token", json={"role": "system_admin"}).status_code == 403
        assert client.get("/api/v1/assets", headers={"Authorization": f"Bearer {ro_token}"}).status_code == 200
        audit_res = client.get("/api/v1/audit/logs?limit=10", headers={"Authorization": f"Bearer {admin_token}"})
        assert audit_res.status_code == 200
        assert any(row["action"] == "LOGIN" for row in audit_res.json())
    finally:
        settings.AUTH_MODE = old_mode


def test_ap_gis_ingestion_validation_and_provenance():
    """Validates AP GeoJSON/CSV ingestion, CRS checks, duplicate rejection, and dataset isolation."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    bad_crs = client.post("/api/v1/gis/import/geojson", json={
        "dataset_name": "Bad CRS Layer",
        "source_department": "APTRANSCO",
        "layer_type": "power_infrastructure",
        "crs": "EPSG:32644",
        "geojson": {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "id": "x1", "properties": {"name": "Sub X", "sector": "PWR"}, "geometry": {"type": "Point", "coordinates": [81.5, 16.5]}}],
        },
    })
    assert bad_crs.status_code == 422

    bad_dup = client.post("/api/v1/gis/import/geojson", json={
        "dataset_name": "Dup Features",
        "source_department": "APDM",
        "layer_type": "shelter_evacuation",
        "crs": "EPSG:4326",
        "geojson": {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "id": "sh-1", "properties": {"name": "Shelter A", "sector": "ADMIN"}, "geometry": {"type": "Point", "coordinates": [81.51, 16.52]}},
                {"type": "Feature", "id": "sh-1", "properties": {"name": "Shelter B", "sector": "ADMIN"}, "geometry": {"type": "Point", "coordinates": [81.53, 16.54]}},
            ],
        },
    })
    assert bad_dup.status_code == 422

    valid_csv = client.post("/api/v1/gis/import/csv", json={
        "dataset_name": "Palakollu Relief Shelters Demo",
        "source_department": "APSDMA Pilot Staging",
        "dataset_version": "2026.1",
        "layer_type": "shelter_evacuation",
        "crs": "EPSG:4326",
        "csv_content": "feature_id,name,sector,lat,lng,district,mandal,criticality\nsh-pk-1,[TEMPLATE] Cyclone Shelter 1,ADMIN,16.5280,81.7300,West Godavari,Palakollu,4\n",
    })
    assert valid_csv.status_code == 201
    ds_id = valid_csv.json()["dataset"]["id"]

    features = client.get(f"/api/v1/gis/features?dataset_id={ds_id}")
    assert features.status_code == 200
    assert len(features.json()) == 1
    assert features.json()[0]["mandal"] == "Palakollu"

    # Ensure seeded asset counts remain uncontaminated by imported GIS reference layer
    assert len(client.get("/api/v1/assets?region=bhimavaram").json()) == 22


def test_csv_formula_neutralization_helper():
    """Verifies spreadsheet formula injection prefixes are neutralized on export."""
    from app.routers.export import _safe_csv_cell

    assert _safe_csv_cell("=CMD|' /C calc'!A0").startswith("'=")
    assert _safe_csv_cell("+1+1").startswith("'+")
    assert _safe_csv_cell("-2+3").startswith("'-")
    assert _safe_csv_cell("@SUM(A1:A2)").startswith("'@")
    assert _safe_csv_cell("Normal Label") == "Normal Label"


def test_login_bruteforce_lockout_and_token_revocation():
    """Verifies per-account/IP brute-force throttling (429) and logout jti revocation (401)."""
    from fastapi.testclient import TestClient
    from app.core.security import hash_password, login_tracker
    from app.database import db_upsert_user
    from main import app

    db_upsert_user("bf_test_user", hash_password("CorrectPilotPass!99"), "district_operator", "BF User", "all")
    login_tracker.clear("bf_test_user", "testclient")

    client = TestClient(app)
    for _ in range(4):
        r = client.post("/api/v1/auth/login", json={"username": "bf_test_user", "password": "wrong"})
        assert r.status_code == 401

    locked = client.post("/api/v1/auth/login", json={"username": "bf_test_user", "password": "wrong"})
    assert locked.status_code == 429
    assert "retry-after" in locked.headers

    still_locked = client.post("/api/v1/auth/login", json={"username": "bf_test_user", "password": "CorrectPilotPass!99"})
    assert still_locked.status_code == 429

    # Clear lock and test token revocation via /auth/logout
    login_tracker.clear("bf_test_user", "testclient")
    ok_res = client.post("/api/v1/auth/login", json={"username": "bf_test_user", "password": "CorrectPilotPass!99"})
    assert ok_res.status_code == 200
    tok = ok_res.json()["access_token"]

    assert client.post("/api/v1/assets/pwr-4/fault", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
    assert client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
    assert client.post("/api/v1/assets/pwr-4/repair", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_rbac_denial_audit_logging_and_all_five_roles():
    """Verifies all 5 RBAC roles against sensitive endpoints and audit logging of RBAC_DENIED."""
    from fastapi.testclient import TestClient
    from app.core.security import create_access_token
    from main import app

    client = TestClient(app)
    ro_tok = create_access_token("role_ro", "readonly_analyst")
    resp_tok = create_access_token("role_resp", "response_officer")
    dist_tok = create_access_token("role_dist", "district_operator")
    aps_tok = create_access_token("role_aps", "apsdma_admin")
    sys_tok = create_access_token("role_sys", "system_admin")

    assert client.post("/api/v1/assets/pwr-4/fault", headers={"Authorization": f"Bearer {resp_tok}"}).status_code == 200
    assert client.post("/api/v1/gis/import/csv", json={
        "dataset_name": "RoleCheck", "source_department": "S", "layer_type": "shelter_evacuation",
        "crs": "EPSG:4326", "csv_content": "feature_id,name,sector,lat,lng\nrc1,S1,ADMIN,16.5,81.5\n",
    }, headers={"Authorization": f"Bearer {resp_tok}"}).status_code == 403
    assert client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {dist_tok}"}).status_code == 403
    assert client.post("/api/v1/auth/users", json={
        "username": "newop", "password": "OperatorPassword!23", "role": "district_operator"
    }, headers={"Authorization": f"Bearer {aps_tok}"}).status_code == 403

    assert client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {aps_tok}"}).status_code == 200
    assert client.get("/api/v1/audit/logs?action=RBAC_DENIED&limit=10", headers={"Authorization": f"Bearer {sys_tok}"}).status_code == 200
    denied_logs = client.get("/api/v1/audit/logs?action=RBAC_DENIED&limit=10", headers={"Authorization": f"Bearer {sys_tok}"}).json()
    assert len(denied_logs) >= 1
    assert any(row["outcome"] == "DENIED" for row in denied_logs)


def test_gis_oversized_cap_and_fast_spatial_validation():
    """Verifies >5000 feature import rejection and O(N) spatial validation latency."""
    import time
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    feats_2500 = [
        {"type": "Feature", "id": f"fast-{i}", "properties": {"name": f"Asset {i}", "sector": "PWR"}, "geometry": {"type": "Point", "coordinates": [81.4 + (i % 100) * 0.002, 16.4 + (i // 100) * 0.002]}}
        for i in range(2500)
    ]
    t0 = time.perf_counter()
    res_2500 = client.post("/api/v1/gis/validate", json={
        "dataset_name": "SpeedCheck", "source_department": "Audit", "layer_type": "power_infrastructure",
        "crs": "EPSG:4326", "geojson": {"type": "FeatureCollection", "features": feats_2500},
    })
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert res_2500.status_code == 200
    assert res_2500.json()["is_valid"] is True
    assert elapsed_ms < 2000.0

    # Adversarial collocated coordinates (2500 identical points must remain O(N) without warning flood)
    collocated_2500 = [
        {"type": "Feature", "id": f"col-{i}", "properties": {"name": f"Same {i}", "sector": "PWR"}, "geometry": {"type": "Point", "coordinates": [81.5, 16.5]}}
        for i in range(2500)
    ]
    t1 = time.perf_counter()
    res_col = client.post("/api/v1/gis/validate", json={
        "dataset_name": "CollocatedCheck", "source_department": "Audit", "layer_type": "power_infrastructure",
        "crs": "EPSG:4326", "geojson": {"type": "FeatureCollection", "features": collocated_2500},
    })
    assert res_col.status_code == 200
    assert (time.perf_counter() - t1) * 1000.0 < 1500.0
    assert len(res_col.json()["warnings"]) <= 50

    feats_5001 = feats_2500 + feats_2500 + [{"type": "Feature", "id": "over-1", "properties": {"name": "Over", "sector": "PWR"}, "geometry": {"type": "Point", "coordinates": [81.5, 16.5]}}]
    res_over = client.post("/api/v1/gis/import/geojson", json={
        "dataset_name": "TooBig", "source_department": "Audit", "layer_type": "power_infrastructure",
        "crs": "EPSG:4326", "geojson": {"type": "FeatureCollection", "features": feats_5001},
    })
    assert res_over.status_code == 422


def test_dangling_edge_and_self_loop_diagnostics():
    """Distinguishes multi-node feedback cycles from self-loops and missing dangling edges."""
    assets = [
        {"id": "n1", "name": "N1", "sector": "PWR", "lat": 16.5, "lng": 81.5, "region": "t", "criticality": 4},
        {"id": "n2", "name": "N2", "sector": "WTR", "lat": 16.51, "lng": 81.51, "region": "t", "criticality": 3},
    ]
    edges = [
        {"from_asset_id": "n1", "to_asset_id": "n1", "dependency_type": "primary_feed", "weight": 1.0},
        {"from_asset_id": "n1", "to_asset_id": "missing-id", "dependency_type": "primary_feed", "weight": 1.0},
        {"from_asset_id": "n1", "to_asset_id": "n2", "dependency_type": "primary_feed", "weight": 1.0},
    ]
    report = CascadeSimulationEngine(assets, edges).validate_graph_integrity()
    assert report["is_dag"] is False
    assert len(report["self_loops"]) == 1
    assert report["feedback_cycles"] == []
    assert report["dangling_edge_count"] == 1


def test_gis_import_failure_transaction_rollback():
    """Verifies atomic rollback if an error occurs mid-way during GIS dataset persistence."""
    import pytest
    from app.database import db_list_gis_datasets, db_save_gis_dataset

    bad_midway = [
        {"feature_id": "ok-1", "name": "Valid", "layer_type": "power_infrastructure", "sector": "PWR", "lat": 16.5, "lng": 81.5},
        {"feature_id": "bad-2", "name": None, "layer_type": "power_infrastructure", "sector": "PWR", "lat": 16.51, "lng": 81.51},
    ]
    with pytest.raises(Exception):
        db_save_gis_dataset(
            dataset_id="ds-rollback-test",
            dataset_name="RollbackCheck",
            source_department="Audit",
            dataset_version="1.0",
            layer_type="power_infrastructure",
            crs="EPSG:4326",
            validation_status="VALIDATED",
            provenance={},
            created_by="audit",
            features=bad_midway,
        )
    ids = {d["id"] for d in db_list_gis_datasets()}
    assert "ds-rollback-test" not in ids


def test_audit_log_append_only_triggers():
    """Verifies SQLite BEFORE UPDATE/DELETE triggers block SQL mutation of audit_logs."""
    import pytest
    import sqlite3
    from app.database import db_get_audit_logs, db_write_audit_log, get_connection

    db_write_audit_log("trig_tester", "system_admin", "TEST_EVENT", "audit", "1", "SUCCESS", "127.0.0.1", "trigger verify")
    rows = db_get_audit_logs(limit=1, action="TEST_EVENT")
    assert len(rows) == 1
    target_id = rows[0]["id"]

    conn = get_connection()
    try:
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("UPDATE audit_logs SET outcome = 'TAMPERED' WHERE id = ?", (target_id,))
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("DELETE FROM audit_logs WHERE id = ?", (target_id,))
    finally:
        conn.close()


def test_strict_mode_all_api_endpoints_enforced():
    """Verifies every /api/v1 operational/schema route rejects anonymous callers with 401 in strict mode."""
    from fastapi.testclient import TestClient
    from app.config import settings
    from main import app

    exempt = {
        "/api/health",
        "/api/health/live",
        "/api/health/ready",
        "/api/v1/auth/login",
        "/api/v1/auth/demo-token",
    }
    old_mode = settings.AUTH_MODE
    try:
        settings.AUTH_MODE = "strict"
        client = TestClient(app)
        checked = 0
        paths = app.openapi().get("paths", {})
        for raw_path, ops in paths.items():
            if not raw_path.startswith("/api") or raw_path in exempt:
                continue
            for method in ops.keys():
                if method.lower() not in ("get", "post", "put", "delete", "patch"):
                    continue
                test_path = raw_path.replace("{asset_id}", "pwr-4").replace("{dataset_id}", "ds-missing")
                resp = client.request(method.upper(), test_path, json={})
                assert resp.status_code == 401, (
                    f"Endpoint {method.upper()} {test_path} returned {resp.status_code} instead of 401 in strict mode"
                )
                checked += 1
        assert checked >= 15
    finally:
        settings.AUTH_MODE = old_mode


def test_legitimate_feedback_cycle_simulation():
    """Verifies bidirectional dependency feedback loops converge cleanly without false rejection."""
    assets = [
        {"id": "P1", "name": "Power Plant", "sector": "PWR", "lat": 16.5, "lng": 81.5, "region": "t", "criticality": 5, "backup_cap_hours": 0},
        {"id": "W1", "name": "Cooling Water", "sector": "WTR", "lat": 16.51, "lng": 81.51, "region": "t", "criticality": 4, "backup_cap_hours": 2},
        {"id": "M1", "name": "Hospital", "sector": "MED", "lat": 16.52, "lng": 81.52, "region": "t", "criticality": 5, "backup_cap_hours": 4},
    ]
    edges = [
        {"from_asset_id": "P1", "to_asset_id": "W1", "dependency_type": "primary_feed", "weight": 1.0},
        {"from_asset_id": "W1", "to_asset_id": "P1", "dependency_type": "cooling_water", "weight": 1.0},
        {"from_asset_id": "P1", "to_asset_id": "M1", "dependency_type": "primary_feed", "weight": 1.0},
    ]
    eng = CascadeSimulationEngine(assets, edges)
    integrity = eng.validate_graph_integrity()
    assert integrity["feedback_cycles"] == [["P1", "W1"]]
    assert set(integrity["feedback_cycles"][0]) == {"P1", "W1"}
    res_t0 = eng.run_simulation(["W1"], time_hour=0)
    assert res_t0["resilience_score"] == 17.9
    res_t4 = eng.run_simulation(["W1"], time_hour=4)
    assert res_t4["resilience_score"] == 0.0


def test_strict_startup_secret_fail_closed():
    """Verifies strict mode refuses startup without a >=32 char DIGITWIN_SECRET_KEY or with wildcard CORS."""
    import os
    import pytest
    from app.config import Settings

    s = Settings()
    old_env = os.environ.get("DIGITWIN_SECRET_KEY")
    try:
        os.environ.pop("DIGITWIN_SECRET_KEY", None)
        s.AUTH_MODE = "strict"
        s.HAS_CONFIGURED_SECRET = False
        s.SECRET_KEY = "ephemeral-not-env-configured-32chars!!"
        with pytest.raises(RuntimeError, match="DIGITWIN_SECRET_KEY"):
            s.validate_startup_security()

        s.HAS_CONFIGURED_SECRET = True
        s.SECRET_KEY = "short"
        with pytest.raises(RuntimeError, match="DIGITWIN_SECRET_KEY"):
            s.validate_startup_security()

        s.SECRET_KEY = "X" * 40
        s.CORS_ORIGINS = ["*"]
        with pytest.raises(RuntimeError, match="wildcard"):
            s.validate_startup_security()

        s.CORS_ORIGINS = ["https://pilot.apsdma.example"]
        s.WORKERS = 2
        s.REDIS_URL = ""
        with pytest.raises(RuntimeError, match="REDIS_URL"):
            s.validate_startup_security()

        # Use an unreachable closed port rather than Compose hostname 'redis' so unit test works inside containers too
        s.REDIS_URL = "redis://127.0.0.1:6399/0"
        with pytest.raises(Exception, match="REDIS_URL|Redis|Connection|refused|111|10061"):
            s.validate_startup_security()

        s.WORKERS = 1
        s.REQUIRE_REDIS_IN_STRICT = False
        s.REDIS_URL = ""
        s.validate_startup_security()
    finally:
        if old_env is not None:
            os.environ["DIGITWIN_SECRET_KEY"] = old_env
        else:
            os.environ.pop("DIGITWIN_SECRET_KEY", None)


def test_district_scope_isolation_all_endpoints():
    """Enforces server-side district_scope across assets, simulation, optimizer, exports, and GIS routes."""
    from fastapi.testclient import TestClient
    from app.core.security import create_access_token
    from main import app

    client = TestClient(app)
    bhm_tok = create_access_token("op_bhm", "district_operator", district_scope="bhimavaram")
    kr_tok = create_access_token("op_kr", "district_operator", district_scope="Krishna")
    wg_tok = create_access_token("op_wg", "district_operator", district_scope="West Godavari")

    # Seed foreign GIS dataset ("Krishna") with West Godavari ("West Godavari") dataset using admin token
    adm_tok = create_access_token("adm_all", "apsdma_admin", district_scope="all")
    res_kr_import = client.post("/api/v1/gis/import/geojson", json={
        "dataset_name": "Krishna Substations",
        "source_department": "APTRANSCO",
        "dataset_version": "1.0",
        "layer_type": "power_infrastructure",
        "crs": "EPSG:4326",
        "geojson": {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "id": "kr-1", "properties": {"name": "[SYN] Krishna Sub", "sector": "PWR", "district": "Krishna"}, "geometry": {"type": "Point", "coordinates": [80.64, 16.51]}}],
        },
    }, headers={"Authorization": f"Bearer {adm_tok}"})
    assert res_kr_import.status_code == 201
    kr_ds_id = res_kr_import.json()["dataset"]["id"]

    # Bhimavaram operator: allowed on bhimavaram, 403 on palakollu & all across all endpoints
    assert client.get("/api/v1/assets?region=bhimavaram", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 200
    assert len(client.get("/api/v1/assets", headers={"Authorization": f"Bearer {bhm_tok}"}).json()) == 22
    assert client.get("/api/v1/assets?region=palakollu", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.get("/api/v1/assets?region=all", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.get("/api/v1/assets/pwr-pk-1", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.post("/api/v1/assets/pwr-pk-1/fault", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.post("/api/v1/assets/pwr-pk-1/repair", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403

    assert client.get("/api/v1/simulation/edges?region=palakollu", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    bhm_edges = client.get("/api/v1/simulation/edges", headers={"Authorization": f"Bearer {bhm_tok}"}).json()
    assert len(bhm_edges) == 30
    assert client.get("/api/v1/simulation/validate-topology?region=palakollu", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "region": "palakollu", "time_hour": 0}, headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "region": "bhimavaram", "manual_fault_ids": ["pwr-pk-1"], "time_hour": 0}, headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.post("/api/v1/simulation/step", json={"scenario_id": "flood", "region": "palakollu", "time_hour": 0, "delta_hours": 1}, headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.post("/api/v1/simulation/reset?region=palakollu", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403

    assert client.post("/api/v1/optimizer/solve?region=palakollu", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.post("/api/v1/optimizer/solve?region=bhimavaram&fault_ids=pwr-pk-1", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.post("/api/v1/optimizer/compare?region=palakollu", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403

    assert client.get("/api/v1/export/report/csv?region=palakollu", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.get("/api/v1/export/report/html?region=palakollu", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 403
    assert client.get("/api/v1/export/report/csv?region=bhimavaram", headers={"Authorization": f"Bearer {bhm_tok}"}).status_code == 200

    # GIS district isolation: Krishna operator sees Krishna, blocked from West Godavari & foreign datasets
    assert client.get("/api/v1/gis/features?district=West%20Godavari", headers={"Authorization": f"Bearer {kr_tok}"}).status_code == 403
    assert client.get(f"/api/v1/gis/features?dataset_id={kr_ds_id}", headers={"Authorization": f"Bearer {wg_tok}"}).status_code == 403
    kr_datasets = client.get("/api/v1/gis/datasets", headers={"Authorization": f"Bearer {kr_tok}"}).json()
    assert any(d["id"] == kr_ds_id for d in kr_datasets)
    assert len(client.get("/api/v1/gis/datasets", headers={"Authorization": f"Bearer {wg_tok}"}).json()) == 0 or all(
        d["id"] != kr_ds_id for d in client.get("/api/v1/gis/datasets", headers={"Authorization": f"Bearer {wg_tok}"}).json()
    )
    assert client.post("/api/v1/gis/import/csv", json={
        "dataset_name": "WG Try By KR", "source_department": "APTRANSCO", "layer_type": "power_infrastructure",
        "crs": "EPSG:4326", "csv_content": "feature_id,name,sector,lat,lng,district\nwgx1,S1,PWR,16.5,81.5,West Godavari\n",
    }, headers={"Authorization": f"Bearer {kr_tok}"}).status_code == 403


def test_redis_shared_multiworker_rate_limit_lockout_and_fail_closed():
    """Verifies cross-worker shared rate limit, brute-force lockout, JTI cache, and strict fail-closed 503."""
    import time
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.config import settings
    from app.core.redis_store import SharedSecurityStore
    from app.core.security import LoginAttemptTracker, RateLimitMiddleware

    class InMemoryRedisStub:
        def __init__(self):
            self.kv = {}
            self.exp = {}

        def _prune(self, key):
            if key in self.exp and time.monotonic() >= self.exp[key]:
                self.kv.pop(key, None)
                self.exp.pop(key, None)

        def ping(self):
            return True

        def incr(self, key):
            self._prune(key)
            val = int(self.kv.get(key, 0)) + 1
            self.kv[key] = str(val)
            return val

        def expire(self, key, ttl):
            self.exp[key] = time.monotonic() + ttl
            return True

        def ttl(self, key):
            self._prune(key)
            if key not in self.exp:
                return -1
            return max(1, int(self.exp[key] - time.monotonic()))

        def get(self, key):
            self._prune(key)
            return self.kv.get(key)

        def setex(self, key, ttl, val):
            self.kv[key] = str(val)
            self.exp[key] = time.monotonic() + ttl
            return True

        def delete(self, key):
            self.kv.pop(key, None)
            self.exp.pop(key, None)
            return 1

    redis_stub = InMemoryRedisStub()
    worker1_store = SharedSecurityStore(client=redis_stub)
    worker2_store = SharedSecurityStore(client=redis_stub)

    # Simulate two independent Uvicorn workers sharing one Redis backend
    app_w1 = FastAPI()
    app_w1.add_middleware(RateLimitMiddleware, max_requests_per_minute=3, store=worker1_store)
    app_w1.get("/api/v1/ping")(lambda: {"worker": 1})

    app_w2 = FastAPI()
    app_w2.add_middleware(RateLimitMiddleware, max_requests_per_minute=3, store=worker2_store)
    app_w2.get("/api/v1/ping")(lambda: {"worker": 2})

    c1, c2 = TestClient(app_w1), TestClient(app_w2)
    assert c1.get("/api/v1/ping").status_code == 200
    assert c2.get("/api/v1/ping").status_code == 200
    assert c1.get("/api/v1/ping").status_code == 200
    throttled = c2.get("/api/v1/ping")
    assert throttled.status_code == 429
    assert "retry-after" in throttled.headers

    # Cross-worker login lockout: 3 failures on Worker 1 + 2 failures on Worker 2 locks across both
    t1 = LoginAttemptTracker(max_failures=5, window_seconds=300, lockout_seconds=60, store=worker1_store)
    t2 = LoginAttemptTracker(max_failures=5, window_seconds=300, lockout_seconds=60, store=worker2_store)
    assert t1.record_failure("pilot_op", "10.0.0.5") == 0
    assert t1.record_failure("pilot_op", "10.0.0.5") == 0
    assert t1.record_failure("pilot_op", "10.0.0.5") == 0
    assert t2.record_failure("pilot_op", "10.0.0.5") == 0
    assert t2.record_failure("pilot_op", "10.0.0.5") == 60
    assert t1.check_locked("pilot_op", "10.0.0.5") > 0

    # Revoked JTI cached by Worker 1 is visible immediately to Worker 2
    worker1_store.cache_revoked_jti("jti-xyz", int(time.time()) + 300, int(time.time()))
    assert worker2_store.is_jti_cached_revoked("jti-xyz") is True

    # Fail-closed check when Redis errors out in strict mode
    class BrokenRedis:
        def incr(self, key):
            raise ConnectionError("Redis unreachable")

    old_mode = settings.AUTH_MODE
    try:
        settings.AUTH_MODE = "strict"
        app_broken = FastAPI()
        app_broken.add_middleware(RateLimitMiddleware, max_requests_per_minute=5, store=SharedSecurityStore(client=BrokenRedis()))
        app_broken.get("/api/v1/ping")(lambda: {"ok": True})
        assert TestClient(app_broken).get("/api/v1/ping").status_code == 503
    finally:
        settings.AUTH_MODE = old_mode


def test_postgres_fail_closed_and_dialect_sql_translation(monkeypatch):
    """
    Verifies PostgreSQL fail-closed behavior when driver is absent plus dialect SQL
    translation across assets, users, revoked_tokens, GIS datasets, and migrations.
    """
    import os
    import pytest
    import app.database as db_mod

    # 1. Fail closed if DATABASE_URL selects PostgreSQL without psycopg installed
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/digitwin")
    assert db_mod.is_postgres_backend() is True
    if not db_mod.PSYCOPG_AVAILABLE:
        with pytest.raises(RuntimeError, match="psycopg"):
            db_mod.get_connection()

    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert db_mod.is_postgres_backend() is False

    # 2. Verify schema_migrations seeded on SQLite & PostGIS DDL parity
    diag = db_mod.db_get_health_diagnostics()
    assert diag["schema_version"] == "001_postgis_schema"
    with open(os.path.join(db_mod.MIGRATIONS_DIR, "001_postgis_schema.sql"), "r", encoding="utf-8") as fh:
        ddl_up = fh.read()
    with open(os.path.join(db_mod.MIGRATIONS_DIR, "002_rollback.sql"), "r", encoding="utf-8") as fh:
        ddl_down = fh.read()
    for tbl in ("revoked_tokens", "schema_migrations", "trg_audit_logs_immutable", "audit_logs", "gis_datasets", "imported_features"):
        assert tbl in ddl_up and tbl in ddl_down

    # 3. Verify Postgres dialect SQL formatting (%s placeholders, PostGIS ST_SetSRID, bool active, rollback)
    executed = []

    class FakePgCursor:
        def __init__(self):
            self._rows = [{"cnt": 0, "id": 1, "username": "pgop", "role": "district_operator", "district_scope": "krishna", "is_active": True, "v": "3.4.0", "version": "001_postgis_schema"}]

        def execute(self, sql, params=()):
            assert "?" not in sql or not params, f"Unconverted '?' placeholder in Postgres query: {sql}"
            executed.append((sql, params))

        def fetchone(self):
            last_sql = executed[-1][0].lower() if executed else ""
            if "from revoked_tokens" in last_sql:
                return {"hit": 1}
            if "from gis_datasets" in last_sql and "count(" not in last_sql:
                return {"id": "ds-pg", "provenance_json": {"districts": ["Krishna"]}}
            return self._rows[0]

        def fetchall(self):
            return []

    class FakePgConn:
        def __init__(self):
            self.committed = False
            self.rolled_back = False

        def cursor(self):
            return FakePgCursor()

        def commit(self):
            self.committed = True

        def rollback(self):
            self.rolled_back = True

        def close(self):
            pass

    fake_pg = FakePgConn()
    monkeypatch.setattr(db_mod, "get_connection", lambda: db_mod.UnifiedConnection(fake_pg, is_pg=True))

    db_mod.db_upsert_user("pgop", "hash1234", "district_operator", "PG Op", "krishna", 1)
    assert any("ON CONFLICT(username)" in s and "%s" in s for s, _ in executed)
    assert any(isinstance(p[-1], bool) and p[-1] is True for s, p in executed if "INSERT INTO users" in s)

    db_mod.db_revoke_token("jti-pg-1", 1900000000)
    assert any("EXTRACT(EPOCH FROM NOW())" in s for s, _ in executed)
    assert db_mod.db_is_token_revoked("jti-pg-1") is True

    db_mod.db_save_gis_dataset(
        dataset_id="ds-pg-1",
        dataset_name="PG Layer",
        source_department="APTRANSCO",
        dataset_version="1.0",
        layer_type="power_infrastructure",
        crs="EPSG:4326",
        validation_status="VALIDATED",
        provenance={"districts": ["Krishna"]},
        created_by="pgop",
        features=[{"feature_id": "f1", "name": "Sub1", "layer_type": "power_infrastructure", "sector": "PWR", "district": "Krishna", "lat": 16.5, "lng": 80.6}],
    )
    assert any("ST_SetSRID(ST_MakePoint(%s, %s), 4326)" in s for s, _ in executed)
    assert fake_pg.committed is True

    pg_diag = db_mod.db_get_health_diagnostics()
    assert pg_diag["database_backend"] == "postgresql+postgis"
    assert pg_diag["postgis_version"] == "3.4.0"


def test_sqlite_backup_and_restore_integrity(tmp_path, monkeypatch):
    """Verifies online SQLite WAL backup, SHA-256 checksum validation, corruption recovery, and row preservation."""
    import os
    import sqlite3
    from app.database import init_db, db_seed_if_empty, db_upsert_user, db_revoke_token, db_write_audit_log, db_get_user, db_is_token_revoked, db_get_audit_logs
    from app.core.security import hash_password
    from app.seed_data import SEED_ASSETS, SEED_EDGES, SEED_SCENARIOS
    from scripts.backup_db import create_backup, restore_backup

    db_file = str(tmp_path / "pilot_test.db")
    monkeypatch.setenv("SQLITE_DB_PATH", db_file)

    init_db()
    db_seed_if_empty(SEED_ASSETS, SEED_EDGES, SEED_SCENARIOS)
    db_upsert_user("restore_op", hash_password("StrongRestorePass!9"), "district_operator", "Restore Op", "bhimavaram", 1)
    db_revoke_token("jti-restore-1", 1900000000)
    db_write_audit_log("restore_op", "district_operator", "BACKUP_DRILL", "db", "1", "SUCCESS", "127.0.0.1", "pre-backup")

    backup_dir = str(tmp_path / "backups")
    bak_path = create_backup(db_file, backup_dir)
    assert os.path.exists(bak_path)
    assert os.path.exists(bak_path + ".sha256")

    # Wipe active operational tables to simulate destructive fault
    conn = sqlite3.connect(db_file)
    conn.execute("DELETE FROM revoked_tokens")
    conn.execute("DELETE FROM users WHERE username = 'restore_op'")
    conn.commit()
    conn.close()
    assert db_get_user("restore_op") is None
    assert db_is_token_revoked("jti-restore-1") is False

    # Restore from verified SHA-256 backup and verify 100% parity
    restore_backup(bak_path, db_file)
    restored_user = db_get_user("restore_op")
    assert restored_user is not None and restored_user["district_scope"] == "bhimavaram"
    assert db_is_token_revoked("jti-restore-1") is True
    assert any(a["action"] == "BACKUP_DRILL" for a in db_get_audit_logs(limit=20, action="BACKUP_DRILL"))


def test_compose_network_isolation_and_tls_manifest_hardening():
    """Static configuration audit verifying Compose port isolation, health dependencies, and Nginx TLS hardening."""
    import os
    import re

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "docker-compose.yml"), "r", encoding="utf-8") as fh:
        compose_txt = fh.read()
    with open(os.path.join(root, "deploy", "nginx-tls.conf"), "r", encoding="utf-8") as fh:
        nginx_tls = fh.read()

    # Only reverse-proxy ports 80/443 may be host-published; internal DB/Redis/FastAPI ports must not be exposed
    assert re.search(r'"8000:8000"', compose_txt) is None
    assert re.search(r'5432:5432', compose_txt) is None
    assert re.search(r'6379:6379', compose_txt) is None
    assert '"80:80"' in compose_txt and '"443:443"' in compose_txt
    assert "internal: true" in compose_txt
    assert "condition: service_healthy" in compose_txt
    assert "pg_isready" in compose_txt and "redis-cli" in compose_txt

    # Nginx TLS 1.2/1.3, HSTS, hidden version, ACME mount, and non-root container check
    with open(os.path.join(root, "Dockerfile"), "r", encoding="utf-8") as fh:
        dockerfile_txt = fh.read()
    assert "USER digitwin" in dockerfile_txt
    assert "/var/www/certbot:ro" in compose_txt
    assert "server_tokens off;" in nginx_tls
    assert "TLSv1.2 TLSv1.3" in nginx_tls
    assert "Strict-Transport-Security" in nginx_tls
    assert "upstream digitwin_api" in nginx_tls
    assert "proxy_pass http://digitwin_api;" in nginx_tls


def test_worker_pid_header_hidden_by_default_and_gated(monkeypatch):
    """Verifies X-Worker-PID header is omitted in default mode and emitted only when test-only flag is enabled."""
    from fastapi.testclient import TestClient
    from app.config import settings
    from main import app

    client = TestClient(app)
    old_val = settings.EXPOSE_WORKER_PID_FOR_TEST
    try:
        settings.EXPOSE_WORKER_PID_FOR_TEST = False
        r_off = client.get("/api/health")
        assert r_off.status_code == 200
        assert "x-worker-pid" not in {k.lower() for k in r_off.headers.keys()}

        settings.EXPOSE_WORKER_PID_FOR_TEST = True
        r_on = client.get("/api/health")
        assert r_on.status_code == 200
        assert r_on.headers.get("X-Worker-PID", "").isdigit()
    finally:
        settings.EXPOSE_WORKER_PID_FOR_TEST = old_val


def test_phase1b_workflow_and_live_verifier_contracts():
    """Verifies Phase 1B workflow & verifier avoid identified CI audit defects."""
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, ".github", "workflows", "phase1b-linux-integration.yml"), "r", encoding="utf-8") as fh:
        wf = fh.read()
    with open(os.path.join(root, "scripts", "verify_live_stack.py"), "r", encoding="utf-8") as fh:
        vs = fh.read()

    assert 'if [ "$READY" != "True" ]; then' in wf
    assert "psql -v ON_ERROR_STOP=1" in wf
    assert "UPDATE audit_logs" in wf and "DELETE FROM audit_logs" in wf
    assert "ROLLBACK;" in wf
    assert 'Pywraplp' in wf or 'Solver.CreateSolver("CBC")' in wf
    wf_exec = "\n".join(line for line in wf.splitlines() if not line.lstrip().startswith("#"))
    assert "FLUSHDB" not in wf_exec and 'DEL "digitwin:rl:198.51.100.77"' in wf_exec
    assert "docker compose restart digitwin" not in wf_exec
    assert "--admin-pass" not in wf and "CI_ADMIN_PASS" in vs
    assert "x-worker-pid" in vs.lower() and "len(pids) >= 2" in vs
    assert "/api/v1/export/report/html" in vs
    assert '"Polygon"' in vs and "198.51.100.77" in vs


def test_unified_postgres_unparameterized_ddl_skips_placeholder_tuple():
    """Regression test: unparameterized PostgreSQL DDL with '%' (e.g. RAISE EXCEPTION) must execute without params tuple."""
    from app.database import UnifiedConnection, _init_postgres_schema

    calls = []

    class _FakePgCursor:
        def execute(self, sql, *args):
            calls.append((sql, args))

        def fetchone(self):
            return None

        def fetchall(self):
            return []

    class _FakePgRawConn:
        def cursor(self):
            return _FakePgCursor()

        def commit(self):
            calls.append(("COMMIT", ()))

        def rollback(self):
            calls.append(("ROLLBACK", ()))

        def close(self):
            pass

    conn = UnifiedConnection(_FakePgRawConn(), is_pg=True)
    _init_postgres_schema(conn)

    assert len(calls) == 3
    assert "pg_advisory_xact_lock" in calls[0][0] and calls[0][1] == ()
    assert "% forbidden" in calls[1][0] and calls[1][1] == ()  # No params tuple passed to raw cursor.execute!
    assert calls[2][0] == "COMMIT"

    # Parameterized PostgreSQL queries still translate '?' to '%s' and forward params tuple
    conn.execute("SELECT * FROM users WHERE username = ?", ("admin",))
    assert calls[-1][0] == "SELECT * FROM users WHERE username = %s"
    assert calls[-1][1] == (("admin",),)


def test_m21_service_class_isolation_and_redundancy_rules():
    """M2.1: Prohibits false cross-sector OR redundancy while preserving within-class OR redundancy and configurability."""
    from app.core.graph_engine import CascadeModelConfig

    assets = [
        {"id": "P1", "name": "Substation A", "sector": "PWR", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 5, "backup_cap_hours": 0},
        {"id": "P2", "name": "Microgrid B", "sector": "PWR", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 4, "backup_cap_hours": 0},
        {"id": "W1", "name": "Water Plant", "sector": "WTR", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 5, "backup_cap_hours": 0},
        {"id": "T1", "name": "Fiber Hub", "sector": "TEL", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 4, "backup_cap_hours": 0},
        {"id": "H1", "name": "Hospital", "sector": "MED", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 5, "backup_cap_hours": 0},
    ]
    edges = [
        {"from_asset_id": "P1", "to_asset_id": "H1", "dependency_type": "Primary Feeder", "weight": 1.0},
        {"from_asset_id": "P2", "to_asset_id": "H1", "dependency_type": "Auxiliary Feeder", "weight": 0.7},
        {"from_asset_id": "W1", "to_asset_id": "H1", "dependency_type": "Clean Water Supply", "weight": 1.0},
        {"from_asset_id": "T1", "to_asset_id": "H1", "dependency_type": "Emergency Telemetry", "weight": 0.9},
    ]
    eng = CascadeSimulationEngine(assets, edges)

    # 1. Single-sector WTR outage is NOT masked by surviving PWR/TEL feeds (no cross-sector OR bug)
    r_wtr = eng.run_simulation(["W1"], time_hour=0)
    h_wtr = {a["id"]: a for a in r_wtr["assets"]}["H1"]
    assert h_wtr["status"] == "disrupted" and h_wtr["operational_capacity"] == 0.0

    # 2. Within-class PWR redundancy (P1 fails, P2 weight=0.7 survives) -> H1 operates at exact 70.0%
    r_pwr_partial = eng.run_simulation(["P1"], time_hour=0)
    h_pwr_partial = {a["id"]: a for a in r_pwr_partial["assets"]}["H1"]
    assert h_pwr_partial["status"] == "degraded" and h_pwr_partial["operational_capacity"] == 70.0

    # 3. Losing BOTH PWR feeds drops H1 to 0.0% even when W1 and T1 remain 100% operational
    r_both_pwr = eng.run_simulation(["P1", "P2"], time_hour=0)
    h_both_pwr = {a["id"]: a for a in r_both_pwr["assets"]}["H1"]
    assert h_both_pwr["status"] == "disrupted" and h_both_pwr["operational_capacity"] == 0.0

    # 4. Simultaneous multi-sector + custom configurable 'all_required_and' for PWR fails when P1 drops
    cfg_strict_series = CascadeModelConfig(class_aggregation={"PWR": "all_required_and", "WTR": "redundant_or", "TEL": "redundant_or", "ACCESS": "redundant_or", "UTILITY": "redundant_or"})
    r_series = eng.run_simulation(["P1"], time_hour=0, config=cfg_strict_series)
    h_series = {a["id"]: a for a in r_series["assets"]}["H1"]
    assert h_series["status"] == "disrupted" and h_series["operational_capacity"] == 0.0


def test_m21_edge_weight_modulation_and_access_localization():
    """M2.1: Proves continuous edge weights drive partial capacity and road ACCESS stays localized."""
    assets = [
        {"id": "B1", "name": "Bridge", "sector": "TRN", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 4, "backup_cap_hours": 0},
        {"id": "P1", "name": "Substation", "sector": "PWR", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 5, "backup_cap_hours": 0},
        {"id": "W_LOW", "name": "Depot Auxiliary", "sector": "WTR", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 3, "backup_cap_hours": 0},
        {"id": "W_HIGH", "name": "Main Pump", "sector": "WTR", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 4, "backup_cap_hours": 0},
    ]
    edges = [
        {"from_asset_id": "B1", "to_asset_id": "P1", "dependency_type": "Emergency Repair Crew Access", "weight": 0.9},
        {"from_asset_id": "P1", "to_asset_id": "W_LOW", "dependency_type": "Auxiliary Lighting", "weight": 0.4},
        {"from_asset_id": "P1", "to_asset_id": "W_HIGH", "dependency_type": "Pump Power", "weight": 0.9},
    ]
    eng = CascadeSimulationEngine(assets, edges)

    # Blocked bridge B1 degrades P1 crew access to 86.5% (1 - 0.15*0.9), but energized W_LOW/W_HIGH stay operational!
    r_bridge = eng.run_simulation(["B1"], time_hour=0)
    by_id_b = {a["id"]: a for a in r_bridge["assets"]}
    assert by_id_b["P1"]["status"] == "degraded" and by_id_b["P1"]["operational_capacity"] == 86.5
    assert by_id_b["P1"]["access_blocked_by"] == ["B1"]
    assert by_id_b["W_LOW"]["status"] == "operational" and by_id_b["W_HIGH"]["status"] == "operational"

    # Direct P1 fault propagates proportional to edge weights (0.4 -> 60.0% retained, 0.9 -> 10.0% retained)
    r_pwr = eng.run_simulation(["P1"], time_hour=0)
    by_id_p = {a["id"]: a for a in r_pwr["assets"]}
    assert by_id_p["W_LOW"]["operational_capacity"] == 60.0
    assert by_id_p["W_HIGH"]["operational_capacity"] == 10.0


def test_m21_double_buffered_permutation_invariance_and_long_cycle():
    """M2.1: Proves feedback cycle & 36-node ring convergence is permutation-invariant and deterministic."""
    import random

    # Asymmetric multi-sector cycle + branch where old in-place pass order could diverge
    base_assets = [
        {"id": "A", "name": "Power", "sector": "PWR", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 5, "backup_cap_hours": 0},
        {"id": "B", "name": "Water", "sector": "WTR", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 4, "backup_cap_hours": 2},
        {"id": "C", "name": "Telco", "sector": "TEL", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 3, "backup_cap_hours": 0},
        {"id": "D", "name": "Med", "sector": "MED", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 5, "backup_cap_hours": 3},
    ]
    base_edges = [
        {"from_asset_id": "A", "to_asset_id": "B", "dependency_type": "Pump Power", "weight": 1.0},
        {"from_asset_id": "B", "to_asset_id": "A", "dependency_type": "Cooling Water", "weight": 0.9},
        {"from_asset_id": "A", "to_asset_id": "C", "dependency_type": "Mast Power", "weight": 0.8},
        {"from_asset_id": "B", "to_asset_id": "D", "dependency_type": "Potable", "weight": 1.0},
        {"from_asset_id": "C", "to_asset_id": "D", "dependency_type": "Comms", "weight": 0.7},
    ]
    rng = random.Random(42)
    ref = CascadeSimulationEngine(base_assets, base_edges).run_simulation(["A"], time_hour=1)
    assert ref["converged"] is True
    for _ in range(15):
        shuffled_a = list(base_assets)
        shuffled_e = list(base_edges)
        rng.shuffle(shuffled_a)
        rng.shuffle(shuffled_e)
        cand = CascadeSimulationEngine(shuffled_a, shuffled_e).run_simulation(["A"], time_hour=1)
        assert cand["resilience_score"] == ref["resilience_score"]
        assert [(x["id"], x["status"], x["operational_capacity"]) for x in cand["assets"]] == [
            (x["id"], x["status"], x["operational_capacity"]) for x in ref["assets"]
        ]

    # 36-node directed cycle (> legacy 30-iteration ceiling) must still converge cleanly
    ring_assets = [
        {"id": f"R-{i:02d}", "name": f"Ring {i}", "sector": "PWR", "lat": 16.5, "lng": 81.5, "region": "ring", "criticality": 3, "backup_cap_hours": 0}
        for i in range(36)
    ]
    ring_edges = [
        {"from_asset_id": f"R-{i:02d}", "to_asset_id": f"R-{(i + 1) % 36:02d}", "dependency_type": "66kV Line", "weight": 1.0}
        for i in range(36)
    ]
    ring_out = CascadeSimulationEngine(ring_assets, ring_edges).run_simulation(["R-00"], time_hour=0)
    assert ring_out["converged"] is True
    assert ring_out["disrupted_count"] == 36
    assert ring_out["resilience_score"] == 0.0


def test_m21_simulation_logs_region_persistence():
    """M2.1: Ensures simulation_logs persists actual scenario region instead of defaulting to bhimavaram."""
    from fastapi.testclient import TestClient
    from app.database import db_get_simulation_logs
    from main import app

    client = TestClient(app)
    res = client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "region": "palakollu", "time_hour": 2})
    assert res.status_code == 200
    body = res.json()
    assert body["converged"] is True and body["iterations"] >= 1
    assert all(e.get("service_class") in ("PWR", "WTR", "TEL", "ACCESS", "UTILITY") for e in body["edges"])

    logs = db_get_simulation_logs(limit=10, region="palakollu")
    assert len(logs) >= 1
    assert logs[0]["region"] == "palakollu" and logs[0]["scenario_id"] == "flood" and logs[0]["sim_time_hour"] == 2


def test_m21_python_javascript_engine_parity():
    """M2.1: Verifies 100% numeric & status parity between Python graph_engine and js/app.js client engine."""
    import json
    import os
    import shutil
    import subprocess
    from app.core.graph_engine import resolve_scenario_disruptions

    node_bin = shutil.which("node") or (
        r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe"
        if os.path.exists(r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe")
        else None
    )
    if not node_bin:
        pytest.skip("Node.js runtime not found for JS parity verification")

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js_path = os.path.join(root, "js", "app.js")
    static_js_path = os.path.join(root, "static", "js", "app.js")
    with open(js_path, "r", encoding="utf-8") as f1, open(static_js_path, "r", encoding="utf-8") as f2:
        assert f1.read() == f2.read(), "js/app.js and static/js/app.js are out of sync"

    js_runner = r"""
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
const sandbox = {
  window: { location: { hostname: 'localhost', origin: 'http://localhost:8000', protocol: 'http:' } },
  document: { getElementById: () => null, addEventListener: () => {}, querySelectorAll: () => [] },
  console, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem: () => {} },
  sessionStorage: { getItem: () => null, setItem: () => {} },
  navigator: { onLine: true }
};
vm.createContext(sandbox);
vm.runInContext(
  src + '\nthis.__runCases = function(cases) { const out = {}; for (const c of cases) { state.activeScenario = c.scenario; state.activeRegion = c.region; state.cycloneSeverity = c.sev; state.cycloneSurgeKm = c.surge; state.simTime = c.hour; state.manualFaultIds = new Set(c.faults || []); state.repairedIds = new Set(c.repairs || []); const snap = evaluateScenarioSnapshot(c.hour); const scoped = snap.assets.filter(a => c.region === "all" || a.region === c.region); const totW = scoped.reduce((s, a) => s + Math.max(1, a.criticality || 3), 0); const wHealth = scoped.reduce((s, a) => s + Math.max(1, a.criticality || 3) * (a.operational_capacity / 100.0), 0); out[c.key] = { resilience: totW ? roundHalfEven1((wHealth / totW) * 100.0) : 0.0, assets: scoped.map(a => [a.id, a.status, a.operational_capacity, a.backup_hours_left, Boolean(a.hazard_exposed), a.exposure_status]).sort((x, y) => x[0] < y[0] ? -1 : 1) }; } return out; };',
  sandbox
);
console.log(JSON.stringify(sandbox.__runCases(JSON.parse(process.argv[2]))));
"""
    cases = []
    for reg in ("bhimavaram", "palakollu", "empty"):
        for sc in ("flood", "cyclone", "grid_trip", "normal"):
            for sev, surge in (("cat1", 8), ("cat3", 12), ("cat4", 12), ("cat4", 20)) if sc == "cyclone" else (("cat4", 12),):
                for hr in (0, 2, 4, 8):
                    cases.append({"key": f"{reg}:{sc}:{sev}:{surge}:{hr}", "region": reg, "scenario": sc, "sev": sev, "surge": surge, "hour": hr})
    cases.append({"key": "manual_repair_bhm", "region": "bhimavaram", "scenario": "cyclone", "sev": "cat4", "surge": 12, "hour": 4, "faults": ["pwr-4"], "repairs": ["pwr-2"]})
    cases.append({"key": "manual_repair_pk", "region": "palakollu", "scenario": "flood", "sev": "cat4", "surge": 12, "hour": 4, "faults": ["pwr-pk-2"], "repairs": ["wtr-pk-1"]})

    js_raw = subprocess.check_output([node_bin, "-e", js_runner, js_path, json.dumps(cases)], text=True)
    js_out = json.loads(js_raw)

    from app.core.spatial_hazard import resolve_spatial_hazard_exposure
    for c in cases:
        reg = c["region"]
        assets = [a for a in SEED_ASSETS if reg == "all" or a["region"] == reg]
        ids = {a["id"] for a in assets}
        edges = [e for e in SEED_EDGES if e["from_asset_id"] in ids and e["to_asset_id"] in ids]
        exp = resolve_spatial_hazard_exposure(c["scenario"], assets, region=reg, cyclone_severity=c["sev"], surge_radius_km=c["surge"])
        rep = set(c.get("repairs") or [])
        init_shocks = [s for s in exp["shock_ids"] if s not in rep]
        py_res = CascadeSimulationEngine(assets, edges).run_simulation(
            init_shocks, time_hour=c["hour"], manual_fault_ids=c.get("faults"), repaired_ids=c.get("repairs"), hazard_exposure=exp
        )
        py_tup = sorted([a["id"], a["status"], a["operational_capacity"], a["backup_hours_left"], bool(a.get("hazard_exposed")), a.get("exposure_status")] for a in py_res["assets"])
        js_entry = js_out[c["key"]]
        assert py_res["resilience_score"] == js_entry["resilience"], f"Resilience mismatch on {c['key']}"
        assert py_tup == js_entry["assets"], f"Asset state/exposure mismatch on {c['key']}"


def test_m22_polygon_boundary_interior_exterior_holes_and_overlap():
    """M2.2: Tests point-in-polygon boundary intersection, outside exclusion, holes, and overlapping polygons."""
    from app.core.spatial_hazard import point_intersects_geojson

    donut = {
        "type": "Polygon",
        "coordinates": [
            [[81.40, 16.40], [81.60, 16.40], [81.60, 16.60], [81.40, 16.60], [81.40, 16.40]],
            [[81.45, 16.45], [81.55, 16.45], [81.55, 16.55], [81.45, 16.55], [81.45, 16.45]],
        ],
    }
    assert point_intersects_geojson(16.42, 81.42, donut) is True     # Strictly inside outer ring, outside hole
    assert point_intersects_geojson(16.40, 81.50, donut) is True     # Directly on outer boundary edge
    assert point_intersects_geojson(16.40, 81.40, donut) is True     # Directly on outer vertex
    assert point_intersects_geojson(16.50, 81.50, donut) is False    # Strictly inside excluded interior hole
    assert point_intersects_geojson(16.45, 81.50, donut) is True     # On interior hole boundary
    assert point_intersects_geojson(16.65, 81.50, donut) is False    # Outside polygon

    overlapping_fc = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": donut},
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[81.48, 16.48], [81.52, 16.48], [81.52, 16.52], [81.48, 16.52], [81.48, 16.48]]]}},
        ],
    }
    assert point_intersects_geojson(16.50, 81.50, overlapping_fc) is True  # Covered by second overlapping zone


def test_m22_polygon_validation_self_intersection_rings_and_crs():
    """M2.2: Rejects unclosed rings, zero-area rings, bowtie self-intersections, and invalid CRS with 422."""
    from fastapi.testclient import TestClient
    from app.core.spatial_hazard import validate_geojson_geometry
    from main import app

    bowtie = {
        "type": "Polygon",
        "coordinates": [[[81.48, 16.50], [81.52, 16.54], [81.52, 16.50], [81.48, 16.54], [81.48, 16.50]]],
    }
    unclosed = {
        "type": "Polygon",
        "coordinates": [[[81.48, 16.50], [81.52, 16.50], [81.52, 16.54], [81.48, 16.54]]],
    }
    zero_area = {
        "type": "Polygon",
        "coordinates": [[[81.48, 16.50], [81.50, 16.50], [81.52, 16.50], [81.48, 16.50]]],
    }
    assert validate_geojson_geometry(bowtie)[0] is False
    assert validate_geojson_geometry(unclosed)[0] is False
    assert validate_geojson_geometry(zero_area)[0] is False

    client = TestClient(app)
    for bad_geom in (bowtie, unclosed, zero_area):
        r_sim = client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "region": "bhimavaram", "hazard_geojson": bad_geom})
        assert r_sim.status_code == 422
        r_gis = client.post("/api/v1/gis/validate", json={
            "dataset_name": "InvalidPoly", "source_department": "Audit", "layer_type": "flood_inundation_zone", "crs": "EPSG:4326",
            "geojson": {"type": "FeatureCollection", "features": [{"type": "Feature", "id": "bad-1", "properties": {"name": "Bad Zone", "sector": "HAZARD"}, "geometry": bad_geom}]},
        })
        assert r_gis.status_code == 200 and r_gis.json()["is_valid"] is False

    r_bad_crs = client.post("/api/v1/gis/validate", json={
        "dataset_name": "WrongCRS", "source_department": "Audit", "layer_type": "flood_inundation_zone", "crs": "EPSG:3857",
        "geojson": {"type": "FeatureCollection", "features": [{"type": "Feature", "id": "ok-1", "properties": {"name": "Z", "sector": "HAZARD"}, "geometry": {"type": "Point", "coordinates": [81.5, 16.5]}}]},
    })
    assert r_bad_crs.status_code == 200 and r_bad_crs.json()["is_valid"] is False


def test_m22_concave_polygon_point_on_surface_inside():
    """M2.2: Ensures ST_PointOnSurface-equivalent representative point falls inside a concave C-shaped polygon."""
    from app.core.spatial_hazard import point_intersects_geojson, representative_point_on_surface

    c_poly = {
        "type": "Polygon",
        "coordinates": [[
            [81.40, 16.40], [81.55, 16.40], [81.55, 16.43], [81.43, 16.43],
            [81.43, 16.57], [81.55, 16.57], [81.55, 16.60], [81.40, 16.60], [81.40, 16.40],
        ]],
    }
    lat, lng, gtype = representative_point_on_surface(c_poly)
    assert gtype == "Polygon" and lat is not None and lng is not None
    assert point_intersects_geojson(lat, lng, c_poly) is True


def test_m22_exposure_only_vs_custom_geojson_and_cyclone_radii():
    """M2.2: Separates exposure_only from tabletop shocks, verifies custom polygons & cyclone radius progression."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    r_exp = client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "region": "bhimavaram", "exposure_only": True})
    assert r_exp.status_code == 200
    b_exp = r_exp.json()
    assert b_exp["assessment_mode"] == "spatial_exposure_only"
    assert sorted(b_exp["exposed_asset_ids"]) == ["pwr-1", "wtr-1", "wtr-5"]
    assert b_exp["disrupted_count"] == 0 and b_exp["resilience_score"] == 100.0
    by_id = {a["id"]: a for a in b_exp["assets"]}
    assert by_id["pwr-1"]["hazard_exposed"] is True and "exposure_only" in by_id["pwr-1"]["damage_basis"]
    assert by_id["med-1"]["hazard_exposed"] is False

    custom_poly = {"type": "Polygon", "coordinates": [[[81.522, 16.518], [81.528, 16.518], [81.528, 16.533], [81.522, 16.533], [81.522, 16.518]]]}
    r_cust = client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "region": "bhimavaram", "hazard_geojson": custom_poly, "exposure_only": True})
    assert r_cust.status_code == 200
    assert sorted(r_cust.json()["exposed_asset_ids"]) == ["med-1", "tel-1"]

    r_8 = client.post("/api/v1/simulation/run", json={"scenario_id": "cyclone", "region": "bhimavaram", "cyclone_severity": "cat4", "surge_radius_km": 8.0, "exposure_only": True}).json()
    r_12 = client.post("/api/v1/simulation/run", json={"scenario_id": "cyclone", "region": "bhimavaram", "cyclone_severity": "cat4", "surge_radius_km": 12.0, "exposure_only": True}).json()
    r_20 = client.post("/api/v1/simulation/run", json={"scenario_id": "cyclone", "region": "bhimavaram", "cyclone_severity": "cat4", "surge_radius_km": 20.0, "exposure_only": True}).json()
    assert r_8["exposed_count"] < r_12["exposed_count"] < r_20["exposed_count"]
    assert "pwr-2" in r_12["exposed_asset_ids"] and "pwr-5" not in r_12["exposed_asset_ids"] and "pwr-5" in r_20["exposed_asset_ids"]

    r_rep = client.post("/api/v1/simulation/run", json={"scenario_id": "cyclone", "region": "bhimavaram", "cyclone_severity": "cat4", "surge_radius_km": 8.0, "repaired_ids": ["pwr-2"]}).json()
    pwr2_rep = {a["id"]: a for a in r_rep["assets"]}["pwr-2"]
    assert pwr2_rep["hazard_exposed"] is True and pwr2_rep["status"] == "operational"


def test_m22_postgis_sql_contract_and_optional_live_equivalence():
    """M2.2: Verifies PostGIS ST_Intersects / ST_Distance::geography / ST_PointOnSurface SQL contracts."""
    import os
    from app.core.spatial_hazard import (
        DEFAULT_CYCLONE_PARAMS,
        DEFAULT_FLOOD_ZONES,
        haversine_distance_m,
        point_intersects_geojson,
        postgis_evaluate_polygon_intersections,
        postgis_evaluate_radial_distances_m,
    )

    executed = []

    class _FakePgConn:
        is_pg = True

        def execute(self, sql, params=()):
            executed.append((sql, params))
            class _R:
                def fetchone(self_inner):
                    if "ST_Intersects" in sql:
                        return {"hit": True}
                    return {"dist_m": 7120.5}
            return _R()

    bhm_assets = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"][:2]
    poly_res = postgis_evaluate_polygon_intersections(_FakePgConn(), bhm_assets, DEFAULT_FLOOD_ZONES["bhimavaram"]["geometry"])
    assert poly_res is not None and len(poly_res) == 2
    assert any("ST_Intersects" in sql and "ST_GeomFromGeoJSON" in sql for sql, _ in executed)

    c_def = DEFAULT_CYCLONE_PARAMS["bhimavaram"]
    dist_res = postgis_evaluate_radial_distances_m(_FakePgConn(), bhm_assets, c_def["center_lat"], c_def["center_lng"])
    assert dist_res is not None and len(dist_res) == 2
    assert any("ST_Distance" in sql and "::geography" in sql for sql, _ in executed)

    pg_url = os.getenv("TEST_POSTGIS_URL") or (os.getenv("DATABASE_URL", "") if os.getenv("DATABASE_URL", "").startswith("postgresql") else "")
    if os.getenv("DIGITWIN_REQUIRE_POSTGIS") == "1" and not pg_url:
        pytest.fail("DIGITWIN_REQUIRE_POSTGIS=1 requires TEST_POSTGIS_URL or a postgresql:// DATABASE_URL")
    if pg_url:
        import psycopg
        from psycopg.rows import dict_row
        from app.database import UnifiedConnection

        raw = psycopg.connect(pg_url, row_factory=dict_row, connect_timeout=5)
        try:
            uconn = UnifiedConnection(raw, is_pg=True)
            all_bhm = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
            fgeom = DEFAULT_FLOOD_ZONES["bhimavaram"]["geometry"]
            pg_hits = postgis_evaluate_polygon_intersections(uconn, all_bhm, fgeom)
            for a in all_bhm:
                assert pg_hits[a["id"]] == point_intersects_geojson(a["lat"], a["lng"], fgeom)
            pg_dists = postgis_evaluate_radial_distances_m(uconn, all_bhm, c_def["center_lat"], c_def["center_lng"])
            for a in all_bhm:
                py_d = haversine_distance_m(c_def["center_lat"], c_def["center_lng"], a["lat"], a["lng"])
                pg_d = pg_dists[a["id"]]
                # PostGIS ::geography uses WGS84 ellipsoid vs spherical Haversine (~0.25-0.5% difference)
                assert abs(pg_d - py_d) <= max(25.0, 0.006 * pg_d)
                for r_m in (8000.0, 12000.0, 20000.0):
                    assert (pg_d <= r_m) == (py_d <= r_m)
        finally:
            raw.close()


def test_m23_bhimavaram_cyclone_cat4_closed_loop_uplift():
    """M2.3: Verifies closed-loop net resilience uplift matches independent re-simulation with zero double counting."""
    from app.core.spatial_hazard import resolve_spatial_hazard_exposure

    bhm_a = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
    bhm_ids = {a["id"] for a in bhm_a}
    bhm_e = [e for e in SEED_EDGES if e["from_asset_id"] in bhm_ids and e["to_asset_id"] in bhm_ids]

    # Case 1: Classic Bhimavaram cyclone cat4 root shocks [pwr-2, tel-1, trn-3] + Case 2: Spatial cat4 12km
    for label, shocks, exp in [
        ("cat4_root_shocks", ["pwr-2", "tel-1", "trn-3"], None),
        ("spatial_cat4_12km", None, resolve_spatial_hazard_exposure("cyclone", bhm_a, "bhimavaram", "cat4", 12.0)),
    ]:
        use_shocks = exp["shock_ids"] if exp else shocks
        eng = CascadeSimulationEngine(bhm_a, bhm_e)
        base_sim = eng.run_simulation(use_shocks, time_hour=0, hazard_exposure=exp)
        opt = RecoveryOptimizer(base_sim["assets"], eng)
        plan = opt.solve_recovery_plan()

        feas_ids = [a["asset_id"] for a in plan["actions"] if a["is_feasible"]]
        indep_after = CascadeSimulationEngine(bhm_a, bhm_e).run_simulation(
            use_shocks, time_hour=0, repaired_ids=feas_ids, hazard_exposure=exp
        )

        assert plan["baseline_resilience_pct"] == base_sim["resilience_score"], label
        assert plan["post_repair_resilience_pct"] == indep_after["resilience_score"], label
        assert plan["net_resilience_gain_pct"] == round(indep_after["resilience_score"] - base_sim["resilience_score"], 1)
        assert abs((plan["direct_resilience_gain_pct"] + plan["indirect_resilience_gain_pct"]) - plan["net_resilience_gain_pct"]) <= 0.15

        # Indirect services must only be non-repaired downstream dependents whose capacity actually rose
        assert plan["indirect_resilience_gain_pct"] >= 0.0
        for comp in plan["strategy_comparisons"]:
            assert comp["projected_resilience_gain"] == f"+{comp['net_resilience_gain_pct']}%"
            assert abs((comp["direct_resilience_gain_pct"] + comp["indirect_resilience_gain_pct"]) - comp["net_resilience_gain_pct"]) <= 0.15


def test_m23_bridge_precedence_schedule_and_shift_horizon():
    """M2.3: Ensures bridge repair trn-3 precedes pwr-1 in schedule windows and constrains shift feasibility."""
    from app.core.spatial_hazard import resolve_spatial_hazard_exposure

    bhm_a = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
    bhm_ids = {a["id"] for a in bhm_a}
    bhm_e = [e for e in SEED_EDGES if e["from_asset_id"] in bhm_ids and e["to_asset_id"] in bhm_ids]

    eng = CascadeSimulationEngine(bhm_a, bhm_e)
    exp = resolve_spatial_hazard_exposure("cyclone", bhm_a, "bhimavaram", "cat4", 20.0)
    sim = eng.run_simulation(exp["shock_ids"], time_hour=0, hazard_exposure=exp)
    opt = RecoveryOptimizer(sim["assets"], eng)

    # With 24h shift window, trn-3 (8h) and downstream pwr-1 (6h) both fit sequentially -> finish at 14h
    plan_24 = opt.solve_recovery_plan(resources={"teams": 8, "techs": 16, "vehicles": 10, "heavy": 4, "pumps": 4, "generators": 4, "max_shift_hours": 24})
    by_id_24 = {a["asset_id"]: a for a in plan_24["actions"]}
    assert by_id_24["trn-3"]["is_feasible"] is True and by_id_24["pwr-1"]["is_feasible"] is True
    assert by_id_24["pwr-1"]["scheduled_start_hr"] >= by_id_24["trn-3"]["scheduled_finish_hr"]
    assert by_id_24["pwr-1"]["scheduled_finish_hr"] == 14
    assert plan_24["estimated_total_hours"] >= 14
    assert "trn-3" in by_id_24["pwr-1"]["priority_rationale"]
    assert len(by_id_24["pwr-1"]["downstream_services"]) >= 1

    # Shrink shift horizon to 12h (< 8h + 6h = 14h): trn-3 (8h) fits, pwr-1 (8+6=14h) must NOT fit!
    plan_12 = opt.solve_recovery_plan(resources={"teams": 8, "techs": 16, "vehicles": 10, "heavy": 4, "pumps": 4, "generators": 4, "max_shift_hours": 12})
    by_id_12 = {a["asset_id"]: a for a in plan_12["actions"]}
    assert by_id_12["trn-3"]["is_feasible"] is True
    assert by_id_12["pwr-1"]["is_feasible"] is False
    assert plan_12["estimated_total_hours"] <= 12


def test_m23_infeasible_zero_repair_and_api_schema_compatibility():
    """M2.3: Explicit infeasibility diagnostics, already-restored nominal state, and REST/export integration."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    # 1. Infeasible shift (1h < min 2h repair)
    res_inf = client.post("/api/v1/optimizer/solve?scenario_id=flood&region=bhimavaram&max_shift_hours=1")
    assert res_inf.status_code == 200
    body_inf = res_inf.json()
    assert body_inf["optimization_status"] == "INFEASIBLE_UNDER_CONSTRAINTS"
    assert body_inf["is_mathematically_optimal"] is False
    assert body_inf["feasible_actions_count"] == 0
    assert len(body_inf["infeasibility_reasons"]) >= 1
    assert body_inf["net_resilience_gain_pct"] == 0.0

    # 2. Zero repairs needed (normal nominal state)
    res_nom = client.post("/api/v1/optimizer/solve?scenario_id=normal&region=bhimavaram")
    assert res_nom.status_code == 200
    body_nom = res_nom.json()
    assert body_nom["optimization_status"] == "NOMINAL_NO_REPAIRS_NEEDED"
    assert body_nom["total_actions_queued"] == 0 and body_nom["estimated_total_hours"] == 0

    # 3. Compare endpoint exposes net/direct/indirect closed-loop uplift fields cleanly
    res_cmp = client.post("/api/v1/optimizer/compare?scenario_id=flood&region=bhimavaram")
    assert res_cmp.status_code == 200
    for c in res_cmp.json()["strategy_comparisons"]:
        assert "net_resilience_gain_pct" in c and "direct_resilience_gain_pct" in c and "indirect_resilience_gain_pct" in c


def test_m23_heuristic_honesty_and_solver_benchmark():
    """M2.3: Heuristic never claims optimality; fails loudly if OR-Tools is required and missing; benchmarks SCIP & CBC."""
    import os
    from app.core.optimizer import ORTOOLS_AVAILABLE
    from app.core.spatial_hazard import resolve_spatial_hazard_exposure

    bhm_a = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
    bhm_ids = {a["id"] for a in bhm_a}
    bhm_e = [e for e in SEED_EDGES if e["from_asset_id"] in bhm_ids and e["to_asset_id"] in bhm_ids]

    eng = CascadeSimulationEngine(bhm_a, bhm_e)
    exp = resolve_spatial_hazard_exposure("cyclone", bhm_a, "bhimavaram", "cat4", 12.0)
    sim = eng.run_simulation(exp["shock_ids"], time_hour=0, hazard_exposure=exp)
    opt = RecoveryOptimizer(sim["assets"], eng)

    h_plan = opt.solve_recovery_plan(force_heuristic=True)
    assert h_plan["is_mathematically_optimal"] is False
    assert "Suboptimal" in h_plan["solver_engine"]

    if os.getenv("DIGITWIN_REQUIRE_ORTOOLS") == "1":
        assert ORTOOLS_AVAILABLE is True, "DIGITWIN_REQUIRE_ORTOOLS=1 set, yet native OR-Tools failed to load"

    if not ORTOOLS_AVAILABLE:
        with pytest.raises(RuntimeError, match="OR-Tools MIP solver"):
            opt.solve_recovery_plan(force_heuristic=False, require_mip=True)
        return

    heur_score = sum(a["restoration_score"] for a in h_plan["actions"] if a["is_feasible"])
    for backend in ("SCIP", "CBC"):
        mip_plan = opt.solve_recovery_plan(force_heuristic=False, preferred_solver=backend, require_mip=True)
        assert mip_plan["is_mathematically_optimal"] is True, backend
        assert mip_plan["optimization_status"] == "OPTIMAL", backend
        assert f"({backend} Branch & Bound" in mip_plan["solver_engine"], mip_plan["solver_engine"]
        mip_score = sum(a["restoration_score"] for a in mip_plan["actions"] if a["is_feasible"])
        assert mip_score >= heur_score - 1e-6, (backend, mip_score, heur_score)


def test_m23_scip_and_cbc_strict_mip_no_silent_fallback():
    """M2.3: Proves strict MIP mode refuses silent fallback, and verifies SCIP/CBC agree across constraints on Linux."""
    import os
    from app.core.optimizer import ORTOOLS_AVAILABLE
    from app.core.spatial_hazard import resolve_spatial_hazard_exposure

    bhm_a = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
    bhm_ids = {a["id"] for a in bhm_a}
    bhm_e = [e for e in SEED_EDGES if e["from_asset_id"] in bhm_ids and e["to_asset_id"] in bhm_ids]
    eng = CascadeSimulationEngine(bhm_a, bhm_e)
    exp20 = resolve_spatial_hazard_exposure("cyclone", bhm_a, "bhimavaram", "cat4", 20.0)
    sim20 = eng.run_simulation(exp20["shock_ids"], time_hour=0, hazard_exposure=exp20)
    opt20 = RecoveryOptimizer(sim20["assets"], eng)

    if not ORTOOLS_AVAILABLE:
        if os.getenv("DIGITWIN_REQUIRE_ORTOOLS") == "1":
            pytest.fail("DIGITWIN_REQUIRE_ORTOOLS=1 set, yet ORTOOLS_AVAILABLE is False")
        with pytest.raises(RuntimeError):
            opt20.solve_recovery_plan(preferred_solver="SCIP", require_mip=True)
        with pytest.raises(RuntimeError):
            opt20.solve_recovery_plan(preferred_solver="CBC", require_mip=True)
        return

    res_tight = {"teams": 2, "techs": 6, "vehicles": 4, "heavy": 2, "pumps": 2, "generators": 2, "max_shift_hours": 12}
    scip_plan = opt20.solve_recovery_plan(resources=res_tight, preferred_solver="SCIP", require_mip=True)
    cbc_plan = opt20.solve_recovery_plan(resources=res_tight, preferred_solver="CBC", require_mip=True)
    heur_plan = opt20.solve_recovery_plan(resources=res_tight, force_heuristic=True)

    scip_obj = sum(a["restoration_score"] for a in scip_plan["actions"] if a["is_feasible"])
    cbc_obj = sum(a["restoration_score"] for a in cbc_plan["actions"] if a["is_feasible"])
    heur_obj = sum(a["restoration_score"] for a in heur_plan["actions"] if a["is_feasible"])
    assert abs(scip_obj - cbc_obj) <= 1e-6
    assert scip_obj >= heur_obj - 1e-6

    # Precedence & infeasible edge cases under strict MIP
    inf_plan = opt20.solve_recovery_plan(resources={**res_tight, "max_shift_hours": 1}, preferred_solver="CBC", require_mip=True)
    assert inf_plan["optimization_status"] == "INFEASIBLE_UNDER_CONSTRAINTS"
    assert inf_plan["is_mathematically_optimal"] is False

    nom_eng = CascadeSimulationEngine(bhm_a, bhm_e)
    nom_sim = nom_eng.run_simulation([], time_hour=0)
    nom_plan = RecoveryOptimizer(nom_sim["assets"], nom_eng).solve_recovery_plan(preferred_solver="SCIP", require_mip=True)
    assert nom_plan["optimization_status"] == "NOMINAL_NO_REPAIRS_NEEDED"
    assert nom_plan["net_resilience_gain_pct"] == 0.0

    # Synthetic knapsack superiority: MIP (SCIP & CBC) finds 120.0 > greedy 75.0 under teams=2
    syn_assets = [
        {"id": "M_TRAP", "name": "General Hospital", "sector": "MED", "lat": 16.5, "lng": 81.5, "region": "syn", "criticality": 5, "backup_cap_hours": 0, "repair_time_hrs": 4, "repair_cost": 40},
        {"id": "T_A", "name": "Relay Alpha", "sector": "TEL", "lat": 16.51, "lng": 81.51, "region": "syn", "criticality": 4, "backup_cap_hours": 0, "repair_time_hrs": 4, "repair_cost": 20},
        {"id": "T_B", "name": "Relay Beta", "sector": "TEL", "lat": 16.52, "lng": 81.52, "region": "syn", "criticality": 4, "backup_cap_hours": 0, "repair_time_hrs": 4, "repair_cost": 20},
    ]
    syn_eng = CascadeSimulationEngine(syn_assets, [])
    syn_sim = syn_eng.run_simulation(["M_TRAP", "T_A", "T_B"], time_hour=0)
    syn_opt = RecoveryOptimizer(syn_sim["assets"], syn_eng, simulation_context=syn_eng.last_run_params)
    syn_res = {"teams": 2, "techs": 10, "vehicles": 10, "heavy": 10, "pumps": 10, "generators": 10, "max_shift_hours": 24}
    syn_h = syn_opt.solve_recovery_plan(resources=syn_res, strategy="bottleneck_cascade", force_heuristic=True)
    syn_s = syn_opt.solve_recovery_plan(resources=syn_res, strategy="bottleneck_cascade", preferred_solver="SCIP", require_mip=True)
    syn_c = syn_opt.solve_recovery_plan(resources=syn_res, strategy="bottleneck_cascade", preferred_solver="CBC", require_mip=True)
    assert [a["asset_id"] for a in syn_h["actions"] if a["is_feasible"]] == ["M_TRAP"]
    assert sorted(a["asset_id"] for a in syn_s["actions"] if a["is_feasible"]) == ["T_A", "T_B"]
    assert sorted(a["asset_id"] for a in syn_c["actions"] if a["is_feasible"]) == ["T_A", "T_B"]


def test_phase2_linux_validation_workflow_contract():
    """Phase 2 CI contract: ensures Phase 2 Ubuntu validation workflow is isolated from Phase 1B and enforces live SCIP/CBC + PostGIS."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p1_wf = open(os.path.join(root, ".github", "workflows", "phase1b-linux-integration.yml"), encoding="utf-8").read()
    p2_wf = open(os.path.join(root, ".github", "workflows", "phase2-linux-validation.yml"), encoding="utf-8").read()
    p2_script = open(os.path.join(root, "scripts", "verify_phase2_linux.py"), encoding="utf-8").read()

    # Phase 1B trigger remains bound strictly to feat/apsdma-pilot-readiness
    assert "feat/apsdma-pilot-readiness" in p1_wf and "feat/apsdma-phase2-scientific-validation" not in p1_wf
    # Phase 2 trigger targets feat/apsdma-phase2-scientific-validation cleanly without modifying main or apsdma-readiness
    assert "feat/apsdma-phase2-scientific-validation" in p2_wf
    assert "DIGITWIN_REQUIRE_ORTOOLS=1" in p2_wf
    assert "DIGITWIN_REQUIRE_POSTGIS=1" in p2_wf
    assert "verify_phase2_linux.py --require-postgis" in p2_wf
    assert "/api/v1/simulation/sensitivity" in p2_wf
    assert "phase2-linux-validation-logs" in p2_wf
    assert 'CreateSolver(backend)' in p2_script and '"SCIP"' in p2_script and '"CBC"' in p2_script
    assert "verify_sensitivity_m24" in p2_script


def test_m23_python_javascript_optimizer_parity():
    """M2.3: Verifies 100% parity between Python heuristic optimizer and js/app.js scoreAndAllocateLocalStrategy."""
    import json
    import os
    import shutil
    import subprocess
    from app.core.spatial_hazard import resolve_spatial_hazard_exposure

    node_bin = shutil.which("node") or (
        r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe"
        if os.path.exists(r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe")
        else None
    )
    if not node_bin:
        pytest.skip("Node.js runtime not found for JS optimizer parity verification")

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js_path = os.path.join(root, "js", "app.js")
    static_js_path = os.path.join(root, "static", "js", "app.js")
    with open(js_path, "r", encoding="utf-8") as f1, open(static_js_path, "r", encoding="utf-8") as f2:
        assert f1.read() == f2.read()

    js_opt_runner = r"""
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
const sandbox = {
  window: { location: { hostname: 'localhost', origin: 'http://localhost:8000', protocol: 'http:' } },
  document: { getElementById: () => null, addEventListener: () => {}, querySelectorAll: () => [] },
  console, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem: () => {} },
  sessionStorage: { getItem: () => null, setItem: () => {} },
  navigator: { onLine: true }
};
vm.createContext(sandbox);
vm.runInContext(
  src + '\nthis.__optCases = function(cases) { const out = {}; for (const c of cases) { state.activeScenario = c.scenario; state.activeRegion = c.region; state.cycloneSeverity = c.sev; state.cycloneSurgeKm = c.surge; state.simTime = c.hour; state.activeStrategy = c.strat; state.resources = { ...c.resources }; state.manualFaultIds = new Set(); state.repairedIds = new Set(); const snap = evaluateScenarioSnapshot(c.hour); state.assets = snap.assets; state.edges = snap.edges; const regAssets = state.assets.filter(a => a.region === c.region); const cands = regAssets.filter(a => a.status === "disrupted" || a.status === "at_risk" || a.status === "degraded"); const res = scoreAndAllocateLocalStrategy(cands, c.resources, c.strat); out[c.key] = { feasibleIds: res.actions.filter(x => x.is_feasible).map(x => [x.asset_id, x.scheduled_start_hr, x.scheduled_finish_hr]), makespan: res.estHours, netGain: res.uplift.net_resilience_gain_pct, directGain: res.uplift.direct_resilience_gain_pct, indirectGain: res.uplift.indirect_resilience_gain_pct }; } return out; };',
  sandbox
);
console.log(JSON.stringify(sandbox.__optCases(JSON.parse(process.argv[2]))));
"""
    resources = {"teams": 6, "techs": 12, "vehicles": 8, "heavy": 3, "pumps": 4, "generators": 4, "max_shift_hours": 24}
    cases = [
        {"key": "bhm_flood", "region": "bhimavaram", "scenario": "flood", "sev": "cat4", "surge": 12, "hour": 0, "strat": "bottleneck_cascade", "resources": resources},
        {"key": "bhm_cyc20", "region": "bhimavaram", "scenario": "cyclone", "sev": "cat4", "surge": 20, "hour": 0, "strat": "bottleneck_cascade", "resources": resources},
        {"key": "pk_flood", "region": "palakollu", "scenario": "flood", "sev": "cat4", "surge": 12, "hour": 2, "strat": "life_safety", "resources": resources},
    ]

    js_raw = subprocess.check_output([node_bin, "-e", js_opt_runner, js_path, json.dumps(cases)], text=True)
    js_out = json.loads(js_raw)

    for c in cases:
        assets = [a for a in SEED_ASSETS if a["region"] == c["region"]]
        ids = {a["id"] for a in assets}
        edges = [e for e in SEED_EDGES if e["from_asset_id"] in ids and e["to_asset_id"] in ids]
        eng = CascadeSimulationEngine(assets, edges)
        exp = resolve_spatial_hazard_exposure(c["scenario"], assets, region=c["region"], cyclone_severity=c["sev"], surge_radius_km=c["surge"])
        sim = eng.run_simulation(exp["shock_ids"], time_hour=c["hour"], hazard_exposure=exp)
        py_plan = RecoveryOptimizer(sim["assets"], eng).solve_recovery_plan(resources=c["resources"], strategy=c["strat"], force_heuristic=True)
        py_feas = [[a["asset_id"], a["scheduled_start_hr"], a["scheduled_finish_hr"]] for a in py_plan["actions"] if a["is_feasible"]]
        j = js_out[c["key"]]
        assert py_feas == j["feasibleIds"], f"Schedule mismatch on {c['key']}: py={py_feas} js={j['feasibleIds']}"
        assert py_plan["estimated_total_hours"] == j["makespan"], f"Makespan mismatch on {c['key']}"
        assert py_plan["net_resilience_gain_pct"] == j["netGain"], f"Net gain mismatch on {c['key']}"
        assert py_plan["direct_resilience_gain_pct"] == j["directGain"], f"Direct gain mismatch on {c['key']}"
        assert py_plan["indirect_resilience_gain_pct"] == j["indirectGain"], f"Indirect gain mismatch on {c['key']}"


def test_m24_uncertainty_register_and_zero_uncertainty_identity():
    """M2.4: Verifies uncertainty provenance register and exact zero-perturbation baseline reproduction."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    reg_res = client.get("/api/v1/simulation/uncertainty-register")
    assert reg_res.status_code == 200
    params = reg_res.json()["parameters"]
    provs = {p["provenance"] for p in params}
    assert {"synthetic_assumption", "observed_or_external", "unknown"}.issubset(provs)
    assert any(p["parameter"] == "flood_depth_fragility_curves" and p["sweepable"] is False for p in params)

    r_base = client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "region": "bhimavaram", "time_hour": 4}).json()
    r_zero = client.post("/api/v1/simulation/sensitivity", json={
        "scenario_id": "flood",
        "region": "bhimavaram",
        "time_hour": 4,
        "lower_pct": 0.0,
        "upper_pct": 0.0,
        "steps_per_parameter": 2,
    })
    assert r_zero.status_code == 200
    body = r_zero.json()
    env = body["envelope"]
    assert env["min_resilience_pct"] == env["baseline_resilience_pct"] == env["max_resilience_pct"] == r_base["resilience_score"]
    assert env["resilience_span_pct"] == 0.0
    assert env["min_makespan_hrs"] == env["baseline_makespan_hrs"] == env["max_makespan_hrs"]
    for act in body["recommendation_robustness"]["all_candidate_actions"]:
        assert act["selection_stability_index"] == 1.0
        assert act["rank_volatility"] == 0
    assert "NOT empirical probability distributions" in body["scientific_disclaimer"]


def test_m24_invalid_bounds_and_computational_cap_rejection():
    """M2.4: Rejects invalid bounds, unknown/unmodeled parameters, and excessive batch counts with 422."""
    from fastapi.testclient import TestClient
    from app.core.sensitivity import validate_sensitivity_bounds
    from main import app

    client = TestClient(app)
    assert client.post("/api/v1/simulation/sensitivity", json={"lower_pct": 5.0, "upper_pct": 20.0}).status_code == 422
    assert client.post("/api/v1/simulation/sensitivity", json={"lower_pct": -20.0, "upper_pct": -5.0}).status_code == 422
    assert client.post("/api/v1/simulation/sensitivity", json={"selected_parameters": ["unknown_param"]}).status_code == 422
    assert client.post("/api/v1/simulation/sensitivity", json={"selected_parameters": ["flood_depth_fragility_curves"]}).status_code == 422
    assert client.post("/api/v1/simulation/sensitivity", json={"steps_per_parameter": 5, "ensemble_samples": 50, "lower_pct": -20.0, "upper_pct": 20.0}).status_code == 422

    with pytest.raises(ValueError, match="exceeds cap"):
        validate_sensitivity_bounds(steps_per_parameter=5, ensemble_samples=50)


def test_m24_monotonicity_cascade_spatial_and_seeded_reproducibility():
    """M2.4: Verifies monotonic response, spatial scaling, seeded determinism, and RBAC district scope enforcement."""
    from fastapi.testclient import TestClient
    from app.core.sensitivity import run_bounded_sensitivity_analysis
    from app.core.security import create_access_token
    from main import app

    bhm_a = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
    bhm_ids = {a["id"] for a in bhm_a}
    bhm_e = [e for e in SEED_EDGES if e["from_asset_id"] in bhm_ids and e["to_asset_id"] in bhm_ids]

    # Backup duration monotonicity at T+6h under cyclone cat4 12km
    res_bk = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="cyclone", region="bhimavaram", time_hour=6,
        selected_parameters=["backup_duration"], lower_pct=-30.0, upper_pct=30.0,
    )
    imp_bk = res_bk["parameter_impacts"][0]
    assert imp_bk["lower_resilience_pct"] <= imp_bk["baseline_resilience_pct"] <= imp_bk["upper_resilience_pct"]

    # Cyclone surge radius & flood zone scale sensitivity propagation
    res_cyc = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="cyclone", region="bhimavaram", time_hour=0, surge_radius_km=12.0,
        selected_parameters=["cyclone_surge_radius", "edge_weight"], lower_pct=-25.0, upper_pct=40.0,
    )
    cyc_imp = {p["parameter"]: p for p in res_cyc["parameter_impacts"]}["cyclone_surge_radius"]
    assert cyc_imp["lower_resilience_pct"] >= cyc_imp["baseline_resilience_pct"] >= cyc_imp["upper_resilience_pct"]
    assert cyc_imp["absolute_resilience_swing_pct"] > 0.0

    res_fl = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="flood", region="bhimavaram", time_hour=0,
        selected_parameters=["flood_zone_scale"], lower_pct=-20.0, upper_pct=50.0,
    )
    assert res_fl["envelope"]["min_resilience_pct"] <= res_fl["envelope"]["max_resilience_pct"]

    # Reproducible seeded joint exploration (same seed -> bit-identical output)
    seed_a = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="cyclone", region="bhimavaram", time_hour=4,
        lower_pct=-20.0, upper_pct=20.0, ensemble_samples=6, random_seed=42,
    )
    seed_b = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="cyclone", region="bhimavaram", time_hour=4,
        lower_pct=-20.0, upper_pct=20.0, ensemble_samples=6, random_seed=42,
    )
    assert seed_a["envelope"] == seed_b["envelope"]
    assert seed_a["parameter_impacts"] == seed_b["parameter_impacts"]
    assert seed_a["recommendation_robustness"]["all_candidate_actions"] == seed_b["recommendation_robustness"]["all_candidate_actions"]
    assert seed_a["total_scenarios_evaluated"] == 1 + (9 * 2) + 6

    # District operator RBAC enforcement on sensitivity endpoint
    client = TestClient(app)
    bhm_tok = create_access_token("bhm_op", "district_operator", district_scope="bhimavaram")
    r_denied = client.post(
        "/api/v1/simulation/sensitivity",
        headers={"Authorization": f"Bearer {bhm_tok}"},
        json={"scenario_id": "flood", "region": "palakollu"},
    )
    assert r_denied.status_code == 403
    r_ok = client.post(
        "/api/v1/simulation/sensitivity",
        headers={"Authorization": f"Bearer {bhm_tok}"},
        json={"scenario_id": "flood", "region": "bhimavaram", "selected_parameters": ["backup_duration"]},
    )
    assert r_ok.status_code == 200


def test_m24_recommendation_robustness_and_python_javascript_sensitivity_parity():
    """M2.4: Verifies infeasible/stability tracking and Python vs js/app.js sensitivity sweep parity."""
    import json
    import shutil
    import subprocess
    from app.core.sensitivity import run_bounded_sensitivity_analysis

    bhm_a = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
    bhm_ids = {a["id"] for a in bhm_a}
    bhm_e = [e for e in SEED_EDGES if e["from_asset_id"] in bhm_ids and e["to_asset_id"] in bhm_ids]

    # Tight resource budget triggers infeasibility under -50% resource drop
    tight_res = {"teams": 1, "techs": 3, "vehicles": 2, "heavy": 1, "pumps": 1, "generators": 1, "max_shift_hours": 10}
    rob = run_bounded_sensitivity_analysis(
        bhm_a, bhm_e, scenario_id="flood", region="bhimavaram", resources=tight_res,
        selected_parameters=["repair_resources", "repair_duration"], lower_pct=-60.0, upper_pct=20.0,
    )
    assert rob["envelope"]["infeasible_scenarios_count"] >= 1
    assert len(rob["recommendation_robustness"]["always_critical_assets"]) >= 1

    # Python vs js/app.js parity check (skipped only if Node.js absent inside slim container)
    node_bin = shutil.which("node") or (
        r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe"
        if os.path.exists(r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe")
        else None
    )
    if not node_bin:
        pytest.skip("Node.js runtime not found for JS sensitivity parity verification")

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rel_a, rel_b in (("js", "static/js"), ("index.html", "static/index.html")):
        if rel_a == "js":
            p1, p2 = os.path.join(root, "js", "app.js"), os.path.join(root, "static", "js", "app.js")
        else:
            p1, p2 = os.path.join(root, "index.html"), os.path.join(root, "static", "index.html")
        assert open(p1, encoding="utf-8").read() == open(p2, encoding="utf-8").read()

    js_sens_runner = r"""
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
const sandbox = {
  window: { location: { hostname: 'localhost', origin: 'http://localhost:8000', protocol: 'http:' } },
  document: { getElementById: () => null, addEventListener: () => {}, querySelectorAll: () => [] },
  console, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem: () => {} },
  sessionStorage: { getItem: () => null, setItem: () => {} },
  navigator: { onLine: true }
};
vm.createContext(sandbox);
vm.runInContext(
  src + '\nthis.__runSens = function(c) { state.activeScenario = c.scenario; state.activeRegion = c.region; state.cycloneSeverity = c.sev; state.cycloneSurgeKm = c.surge; state.simTime = c.hour; state.activeStrategy = c.strat; state.resources = { ...c.resources }; state.manualFaultIds = new Set(); state.repairedIds = new Set(); return runLocalBoundedSensitivity({ lower_pct: c.lo, upper_pct: c.hi }); };',
  sandbox
);
console.log(JSON.stringify(sandbox.__runSens(JSON.parse(process.argv[2]))));
"""
    resources = {"teams": 6, "techs": 12, "vehicles": 8, "heavy": 3, "pumps": 4, "generators": 4, "max_shift_hours": 24}
    for case in (
        {"scenario": "flood", "region": "bhimavaram", "sev": "cat4", "surge": 12, "hour": 4, "strat": "bottleneck_cascade", "resources": resources, "lo": -20.0, "hi": 20.0},
        {"scenario": "cyclone", "region": "bhimavaram", "sev": "cat4", "surge": 12, "hour": 0, "strat": "bottleneck_cascade", "resources": resources, "lo": -20.0, "hi": 20.0},
    ):
        js_out = json.loads(subprocess.check_output([node_bin, "-e", js_sens_runner, os.path.join(root, "js", "app.js"), json.dumps(case)], text=True))
        py_out = run_bounded_sensitivity_analysis(
            bhm_a, bhm_e,
            scenario_id=case["scenario"], region=case["region"], time_hour=case["hour"],
            cyclone_severity=case["sev"], surge_radius_km=case["surge"],
            resources=resources, strategy=case["strat"],
            lower_pct=case["lo"], upper_pct=case["hi"],
        )
        assert js_out["envelope"]["min_resilience_pct"] == py_out["envelope"]["min_resilience_pct"]
        assert js_out["envelope"]["baseline_resilience_pct"] == py_out["envelope"]["baseline_resilience_pct"]
        assert js_out["envelope"]["max_resilience_pct"] == py_out["envelope"]["max_resilience_pct"]
        assert js_out["total_scenarios_evaluated"] == py_out["total_scenarios_evaluated"] == 19


def test_m24_irregular_concave_polygon_hole_and_multipolygon_parity():
    """M2.4: Verifies Python/JS ST_PointOnSurface scaling parity on concave polygons with holes and MultiPolygons."""
    import json
    import shutil
    import subprocess
    from app.core.sensitivity import _scale_geojson_geometry, run_bounded_sensitivity_analysis
    from app.core.spatial_hazard import (
        point_intersects_geojson,
        representative_point_on_surface,
        validate_geojson_geometry,
    )

    node_bin = shutil.which("node") or (
        r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe"
        if os.path.exists(r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe")
        else None
    )
    if not node_bin:
        pytest.skip("Node.js runtime not found for irregular polygon JS parity verification")

    # 1. Irregular C-shaped concave polygon where bbox center sits OUTSIDE the concave notch, plus an interior exclusion hole
    concave_with_hole = {
        "type": "Polygon",
        "coordinates": [
            [
                [81.45, 16.50], [81.56, 16.50], [81.56, 16.53], [81.49, 16.53],
                [81.49, 16.58], [81.56, 16.58], [81.56, 16.61], [81.45, 16.61], [81.45, 16.50],
            ],
            [
                [81.46, 16.545], [81.48, 16.545], [81.48, 16.565], [81.46, 16.565], [81.46, 16.545],
            ],
        ],
    }
    # 2. Disconnected 2-lobe MultiPolygon spanning western and eastern Bhimavaram assets
    multipoly = {
        "type": "MultiPolygon",
        "coordinates": [
            [[[81.452, 16.548], [81.498, 16.548], [81.498, 16.602], [81.452, 16.602], [81.452, 16.548]]],
            [[[81.520, 16.515], [81.555, 16.515], [81.555, 16.550], [81.520, 16.550], [81.520, 16.515]]],
        ],
    }

    assert validate_geojson_geometry(concave_with_hole)[0] is True
    assert validate_geojson_geometry(multipoly)[0] is True

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bhm_a = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
    bhm_ids = {a["id"] for a in bhm_a}
    bhm_e = [e for e in SEED_EDGES if e["from_asset_id"] in bhm_ids and e["to_asset_id"] in bhm_ids]

    js_runner = r"""
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
const sandbox = {
  window: { location: { hostname: 'localhost', origin: 'http://localhost:8000', protocol: 'http:' } },
  document: { getElementById: () => null, addEventListener: () => {}, querySelectorAll: () => [] },
  console, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem: () => {} },
  sessionStorage: { getItem: () => null, setItem: () => {} },
  navigator: { onLine: true }
};
vm.createContext(sandbox);
vm.runInContext(
  src + '\nthis.__polyCheck = function(p) { const out = {}; out.rep = representativePointOnSurfaceJS(p.geom); out.scaledDown = scaleGeoJsonPolygonJS(p.geom, 0.8); out.scaledUp = scaleGeoJsonPolygonJS(p.geom, 1.35); out.hitsDown = p.assets.filter(a => pointIntersectsGeoJSONJS(a.lat, a.lng, out.scaledDown)).map(a => a.id).sort(); out.hitsUp = p.assets.filter(a => pointIntersectsGeoJSONJS(a.lat, a.lng, out.scaledUp)).map(a => a.id).sort(); state.activeScenario = "flood"; state.activeRegion = "bhimavaram"; state.cycloneSeverity = "cat4"; state.cycloneSurgeKm = 12; state.simTime = 0; state.activeStrategy = "bottleneck_cascade"; state.resources = { ...p.resources }; state.manualFaultIds = new Set(); state.repairedIds = new Set(); out.sens = runLocalBoundedSensitivity({ lower_pct: -30.0, upper_pct: 40.0, hazardGeoJson: p.geom }); return out; };',
  sandbox
);
console.log(JSON.stringify(sandbox.__polyCheck(JSON.parse(process.argv[2]))));
"""
    resources = {"teams": 6, "techs": 12, "vehicles": 8, "heavy": 3, "pumps": 4, "generators": 4, "max_shift_hours": 24}

    for label, geom in (("concave_with_hole", concave_with_hole), ("multipolygon", multipoly)):
        py_lat, py_lng, py_type = representative_point_on_surface(geom)
        py_down = _scale_geojson_geometry(geom, 0.8)
        py_up = _scale_geojson_geometry(geom, 1.35)
        assert validate_geojson_geometry(py_down)[0] is True, label
        assert validate_geojson_geometry(py_up)[0] is True, label
        assert point_intersects_geojson(py_lat, py_lng, geom) is True, label

        js_res = json.loads(
            subprocess.check_output(
                [
                    node_bin,
                    "-e",
                    js_runner,
                    os.path.join(root, "js", "app.js"),
                    json.dumps({"geom": geom, "assets": bhm_a, "resources": resources}),
                ],
                text=True,
            )
        )

        # Representative ST_PointOnSurface matches strictly and lies inside polygon
        assert abs(js_res["rep"][0] - py_lat) <= 1e-6 and abs(js_res["rep"][1] - py_lng) <= 1e-6, label
        assert js_res["rep"][2] == py_type
        assert validate_geojson_geometry(js_res["scaledDown"])[0] is True
        assert validate_geojson_geometry(js_res["scaledUp"])[0] is True
        assert js_res["scaledDown"] == py_down, f"Down-scaled geometry mismatch on {label}"
        assert js_res["scaledUp"] == py_up, f"Up-scaled geometry mismatch on {label}"

        py_hits_down = sorted(a["id"] for a in bhm_a if point_intersects_geojson(a["lat"], a["lng"], py_down))
        py_hits_up = sorted(a["id"] for a in bhm_a if point_intersects_geojson(a["lat"], a["lng"], py_up))
        assert js_res["hitsDown"] == py_hits_down, (label, js_res["hitsDown"], py_hits_down)
        assert js_res["hitsUp"] == py_hits_up, (label, js_res["hitsUp"], py_hits_up)

        py_sens = run_bounded_sensitivity_analysis(
            bhm_a, bhm_e, scenario_id="flood", region="bhimavaram", time_hour=0,
            resources=resources, strategy="bottleneck_cascade",
            lower_pct=-30.0, upper_pct=40.0, hazard_geojson=geom,
        )
        assert js_res["sens"]["envelope"]["min_resilience_pct"] == py_sens["envelope"]["min_resilience_pct"], label
        assert js_res["sens"]["envelope"]["baseline_resilience_pct"] == py_sens["envelope"]["baseline_resilience_pct"], label
        assert js_res["sens"]["envelope"]["max_resilience_pct"] == py_sens["envelope"]["max_resilience_pct"], label


def test_m25_gis_workspace_simulation_provenance_and_fragility():
    """M2.5 (T3.2): Imported GIS datasets activate as runnable twins with provenance, fragility checks, and RBAC."""
    from fastapi.testclient import TestClient
    from app.core.security import create_access_token
    from main import app

    client = TestClient(app)
    adm_tok = create_access_token("m25_admin", "apsdma_admin", district_scope="all")
    kr_tok = create_access_token("m25_kr", "district_operator", district_scope="Krishna")
    gnt_tok = create_access_token("m25_gnt", "district_operator", district_scope="Guntur")

    infra_payload = {
        "dataset_name": "[SYN] Krishna Substation-Water-Med Pilot Extract",
        "source_department": "APTRANSCO_PILOT_SYNTHETIC",
        "dataset_version": "2.0",
        "layer_type": "power_infrastructure",
        "crs": "EPSG:4326",
        "geojson": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": "kr-pwr-1",
                    "properties": {
                        "name": "[SYN] Vijayawada Low-Plinth Sub",
                        "sector": "PWR",
                        "district": "Krishna",
                        "mandal": "Vijayawada",
                        "criticality": 5,
                        "backup_minutes": 120,
                        "plinth_elevation_m": 0.5,
                        "flood_failure_depth_m": 1.0,
                    },
                    "geometry": {"type": "Point", "coordinates": [80.640, 16.510]},
                },
                {
                    "type": "Feature",
                    "id": "kr-pwr-elev",
                    "properties": {
                        "name": "[SYN] Elevated Flood-Safe Sub",
                        "sector": "PWR",
                        "district": "Krishna",
                        "mandal": "Vijayawada",
                        "criticality": 4,
                        "plinth_elevation_m": 3.0,
                        "flood_failure_depth_m": 1.0,
                    },
                    "geometry": {"type": "Point", "coordinates": [80.642, 16.512]},
                },
                {
                    "type": "Feature",
                    "id": "kr-wtr-1",
                    "properties": {
                        "name": "[SYN] Krishna Headworks",
                        "sector": "WTR",
                        "district": "Krishna",
                        "mandal": "Vijayawada",
                        "criticality": 4,
                        "backup_cap_hours": 2,
                        "depends_on": [{"from_asset_id": "kr-pwr-1", "dependency_type": "Main 33kV Feed", "weight": 1.0}],
                    },
                    "geometry": {"type": "Point", "coordinates": [80.645, 16.515]},
                },
                {
                    "type": "Feature",
                    "id": "kr-med-1",
                    "properties": {
                        "name": "[SYN] Krishna General Hospital",
                        "sector": "MED",
                        "district": "Krishna",
                        "mandal": "Vijayawada",
                        "criticality": 5,
                        "backup_cap_hours": 4,
                    },
                    "geometry": {"type": "Point", "coordinates": [80.646, 16.516]},
                },
            ],
        },
    }
    hazard_payload = {
        "dataset_name": "[SYN] Krishna River Flood Depth Polygon",
        "source_department": "CWC_SYNTHETIC_SAMPLE",
        "dataset_version": "1.0",
        "layer_type": "flood_inundation_zone",
        "crs": "EPSG:4326",
        "geojson": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": "kr-fz-1",
                    "properties": {"name": "Flood 2.0m Zone", "sector": "HAZARD", "district": "Krishna", "depth_m": 2.0},
                    "geometry": {"type": "Polygon", "coordinates": [[[80.635, 16.505], [80.650, 16.505], [80.650, 16.520], [80.635, 16.520], [80.635, 16.505]]]},
                }
            ],
        },
    }

    r1 = client.post("/api/v1/gis/import/geojson", json=infra_payload, headers={"Authorization": f"Bearer {adm_tok}"})
    r2 = client.post("/api/v1/gis/import/geojson", json=hazard_payload, headers={"Authorization": f"Bearer {adm_tok}"})
    assert r1.status_code == 201 and r2.status_code == 201
    ds_id = r1.json()["dataset"]["id"]
    hz_id = r2.json()["dataset"]["id"]

    # Guntur operator denied 403 on Krishna GIS workspace; Krishna operator allowed 200
    assert client.post(
        f"/api/v1/gis/datasets/{ds_id}/simulate",
        json={"hazard_dataset_id": hz_id, "scenario_id": "flood", "time_hour": 0},
        headers={"Authorization": f"Bearer {gnt_tok}"},
    ).status_code == 403

    sim_res = client.post(
        f"/api/v1/gis/datasets/{ds_id}/simulate",
        json={"hazard_dataset_id": hz_id, "scenario_id": "flood", "time_hour": 3, "auto_infer_proximity_edges": True},
        headers={"Authorization": f"Bearer {kr_tok}"},
    )
    assert sim_res.status_code == 200
    body = sim_res.json()
    # Physical depth check: kr-pwr-1 fails (2.0 - 0.5 = 1.5 >= 1.0), kr-pwr-elev survives (2.0 - 3.0 = -1.0 < 1.0)
    assert "kr-pwr-1" in body["physical_fragility_evaluation"]["calibrated_shock_ids"]
    assert "kr-pwr-elev" in body["physical_fragility_evaluation"]["calibrated_surviving_ids"]
    assert body["explicit_edge_count"] == 1
    assert body["proximity_edge_count"] >= 1
    by_id = {a["id"]: a for a in body["assets"]}
    assert by_id["kr-pwr-1"]["status"] == "disrupted"
    assert by_id["kr-pwr-elev"]["status"] == "operational"
    # At T+3h (> backup 2h), kr-wtr-1 exhausted reserves via explicit dependency kr-pwr-1
    assert by_id["kr-wtr-1"]["status"] == "disrupted"

    # CSV export stamps explicit GIS provenance when dataset_id is passed, and enforces scope across districts
    r_csv = client.get(f"/api/v1/export/report/csv?scenario_id=flood&region=bhimavaram&dataset_id={ds_id}")
    assert r_csv.status_code == 200 and ds_id in r_csv.text
    r_csv_forbidden = client.get(
        f"/api/v1/export/report/csv?scenario_id=flood&region=guntur&dataset_id={ds_id}",
        headers={"Authorization": f"Bearer {gnt_tok}"},
    )
    assert r_csv_forbidden.status_code == 403

    # Audit regression: shallow Zone A (0.2m) vs deep Zone B (2.5m) must evaluate per-asset intersecting depth locally
    from app.core.gis_workspace import evaluate_physical_fragility_if_supplied
    local_frag = evaluate_physical_fragility_if_supplied(
        assets=[
            {"id": "a-shallow", "lat": 16.51, "lng": 80.61, "plinth_elevation_m": 0.0, "flood_failure_depth_m": 0.5},
            {"id": "a-deep", "lat": 16.81, "lng": 80.81, "plinth_elevation_m": 0.0, "flood_failure_depth_m": 0.5},
        ],
        hazard_features=[
            {"type": "Feature", "properties": {"depth_m": 0.2}, "geometry": {"type": "Polygon", "coordinates": [[[80.60, 16.50], [80.62, 16.50], [80.62, 16.52], [80.60, 16.52], [80.60, 16.50]]]}},
            {"type": "Feature", "properties": {"depth_m": 2.5}, "geometry": {"type": "Polygon", "coordinates": [[[80.80, 16.80], [80.82, 16.80], [80.82, 16.82], [80.80, 16.82], [80.80, 16.80]]]}},
        ],
        exposed_ids=["a-shallow", "a-deep"],
    )
    assert local_frag["calibrated_surviving_ids"] == ["a-shallow"]
    assert local_frag["calibrated_shock_ids"] == ["a-deep"]

    # Audit regression: external department import must NOT mark is_authorized_demo_template=True, and CSV retains backup/plinth columns
    r_ext_csv = client.post(
        "/api/v1/gis/import/csv",
        json={
            "dataset_name": "Authorized Feeders Batch",
            "source_department": "APTRANSCO",
            "dataset_version": "2.0",
            "layer_type": "power_infrastructure",
            "crs": "EPSG:4326",
            "csv_content": (
                "feature_id,name,sector,lat,lng,district,mandal,criticality,backup_minutes,plinth_elevation_m\n"
                "ap-sub-99,Krishna Authorized Feeder,PWR,16.512,80.642,Krishna,Vijayawada,5,180,1.25\n"
            ),
        },
        headers={"Authorization": f"Bearer {adm_tok}"},
    )
    assert r_ext_csv.status_code == 201
    ext_ds_id = r_ext_csv.json()["dataset"]["id"]
    ext_meta = next(d for d in client.get("/api/v1/gis/datasets", headers={"Authorization": f"Bearer {adm_tok}"}).json() if d["id"] == ext_ds_id)
    assert ext_meta["provenance"]["is_authorized_demo_template"] is False
    ext_feats = client.get(f"/api/v1/gis/features?dataset_id={ext_ds_id}", headers={"Authorization": f"Bearer {adm_tok}"}).json()
    assert ext_feats[0]["properties"]["backup_cap_hours"] == 3.0
    assert ext_feats[0]["properties"]["plinth_elevation_m"] == 1.25


def test_m25_agency_etl_cli_and_historical_replay_harness(tmp_path):
    """M2.5 / T3.3 & T6.1: Tests CSV->GeoJSON ETL conversion and historical outage replay CLI."""
    import json
    import subprocess
    from app.core.historical_replay import evaluate_historical_replay

    csv_file = tmp_path / "ap_sample.csv"
    csv_file.write_text(
        "feature_id,name,sector,lat,lng,district,mandal,criticality,backup_minutes,repair_time_minutes\n"
        "etl-1,[SYN] Feeder A,PWR,16.544,81.521,West Godavari,Bhimavaram,5,180,300\n"
        "etl-2,[SYN] Pump B,WTR,16.546,81.523,West Godavari,Bhimavaram,4,120,240\n",
        encoding="utf-8",
    )
    out_file = tmp_path / "validated.json"
    etl_cmd = [
        sys.executable,
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "prepare_ap_gis.py"),
        "--input", str(csv_file),
        "--output", str(out_file),
        "--dataset-name", "Test ETL",
        "--source-department", "RWS_SYNTHETIC",
        "--layer-type", "power_infrastructure",
    ]
    res = subprocess.run(etl_cmd, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    parsed = json.loads(out_file.read_text(encoding="utf-8"))
    f0 = parsed["geojson"]["features"][0]
    assert f0["properties"]["backup_cap_hours"] == 3.0
    assert f0["properties"]["repair_time_hrs"] == 5

    # Historical replay template CLI test
    tpl_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "docs", "apsdma", "templates", "historical_event_schema.json")
    hist_out = tmp_path / "replay_report.json"
    hist_res = subprocess.run(
        [sys.executable, os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "validate_historical.py"), "--input", tpl_path, "--output", str(hist_out)],
        capture_output=True, text=True,
    )
    assert hist_res.returncode == 0, hist_res.stderr
    rep = json.loads(hist_out.read_text(encoding="utf-8"))
    assert rep["exact_state_agreement_pct"] == 100.0
    assert rep["mttr_mae_hours"] == 0.25

    # Verify mismatch triggers false_positive / false_negative cascade diagnostics cleanly
    tpl_data = json.loads(open(tpl_path, encoding="utf-8").read())
    tpl_data["checkpoints"][0]["observed_states"]["wtp-01"] = "operational"
    rep_err = evaluate_historical_replay(tpl_data)
    assert len(rep_err["false_positive_cascades"]) == 1
    assert rep_err["disruption_precision"] < 1.0

    # Zero true-positives with non-zero false-negatives must yield precision 0.0 (not 1.0)
    fn_only = json.loads(open(tpl_path, encoding="utf-8").read())
    fn_only["event_metadata"]["scenario_id"] = "normal"
    fn_only["event_metadata"]["initial_shock_ids"] = []
    rep_fn = evaluate_historical_replay(fn_only)
    assert rep_fn["confusion_matrix"]["fn"] > 0 and rep_fn["disruption_precision"] == 0.0


def test_t41_counterfactual_bottleneck_and_marginal_resource_advisor():
    """T4.1: Verifies deterministic node fragility ranking, +1 marginal resource unlocks, RBAC, and JS parity."""
    import json
    import shutil
    import subprocess
    from fastapi.testclient import TestClient
    from app.core.counterfactuals import compute_counterfactual_bottlenecks
    from app.core.security import create_access_token
    from main import app

    client = TestClient(app)
    res_cf = client.post("/api/v1/optimizer/counterfactuals?scenario_id=flood&region=bhimavaram&teams=2&heavy=1&max_shift_hours=12")
    assert res_cf.status_code == 200
    body = res_cf.json()
    assert len(body["top_node_bottlenecks"]) >= 1
    assert len(body["marginal_resource_counterfactuals"]) == 7
    assert "Zero ML/AI" in body["methodology_note"]

    # Cross-district RBAC denied on counterfactuals endpoint
    bhm_tok = create_access_token("cf_op", "district_operator", district_scope="bhimavaram")
    assert client.post(
        "/api/v1/optimizer/counterfactuals?scenario_id=flood&region=palakollu",
        headers={"Authorization": f"Bearer {bhm_tok}"},
    ).status_code == 403

    # Direct check against independent simulation for top node bottleneck
    bhm_a = [a for a in SEED_ASSETS if a["region"] == "bhimavaram"]
    bhm_ids = {a["id"] for a in bhm_a}
    bhm_e = [e for e in SEED_EDGES if e["from_asset_id"] in bhm_ids and e["to_asset_id"] in bhm_ids]
    cf = compute_counterfactual_bottlenecks(bhm_a, bhm_e, ["pwr-1", "wtr-1", "wtr-5"], time_hour=0)
    top = cf["top_node_bottlenecks"][0]
    indep = CascadeSimulationEngine(bhm_a, bhm_e).run_simulation(["pwr-1", "wtr-1", "wtr-5"], time_hour=0, repaired_ids=[top["asset_id"]])
    assert top["counterfactual_resilience_pct"] == indep["resilience_score"]

    node_bin = shutil.which("node") or (
        r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe"
        if os.path.exists(r"C:\Users\MOKSHAGNA\AppData\Local\Programs\nodejs\node.exe")
        else None
    )
    if node_bin:
        js_runner = r"""
const fs = require('fs'); const vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
const sandbox = { window: { location: { hostname: 'localhost', origin: 'http://localhost:8000', protocol: 'http:' } }, document: { getElementById: () => null, addEventListener: () => {}, querySelectorAll: () => [] }, console, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem: () => {} }, sessionStorage: { getItem: () => null, setItem: () => {} }, navigator: { onLine: true } };
vm.createContext(sandbox);
vm.runInContext(src + '\nthis.__cf = function() { state.activeScenario="flood"; state.activeRegion="bhimavaram"; state.simTime=0; state.manualFaultIds=new Set(); state.repairedIds=new Set(); const snap=evaluateScenarioSnapshot(0); state.assets=snap.assets; state.edges=snap.edges; return computeLocalCounterfactualsJS(); };', sandbox);
console.log(JSON.stringify(sandbox.__cf()));
"""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        js_cf = json.loads(subprocess.check_output([node_bin, "-e", js_runner, os.path.join(root, "js", "app.js")], text=True))
        assert js_cf["top_node_bottlenecks"][0]["asset_id"] == top["asset_id"]
        assert js_cf["top_node_bottlenecks"][0]["single_node_resilience_uplift_pct"] == top["single_node_resilience_uplift_pct"]


def test_t52_health_liveness_and_readiness_fail_closed_probes():
    """T5.2: Verifies /api/health/live and fail-closed 503 on /api/health/ready when dependency fails."""
    from fastapi.testclient import TestClient
    from main import app
    import main as main_mod

    client = TestClient(app)
    r_live = client.get("/api/health/live")
    assert r_live.status_code == 200 and r_live.json()["status"] == "alive"

    r_ready = client.get("/api/health/ready")
    assert r_ready.status_code == 200 and r_ready.json()["status"] == "ready"

    old_fn = main_mod.db_get_health_diagnostics
    def _broken_db():
        raise RuntimeError("Simulated DB outage")
    main_mod.db_get_health_diagnostics = _broken_db
    try:
        r_down = client.get("/api/health/ready")
        assert r_down.status_code == 503 and r_down.json()["status"] == "not_ready"
    finally:
        main_mod.db_get_health_diagnostics = old_fn


def test_public_demo_readonly_protection_and_render_contract():
    """Verifies public demo read-only mode blocks DB mutations & admin tokens while keeping simulation/optimizer interactive."""
    from fastapi.testclient import TestClient
    from app.config import settings
    from main import app

    old_auth = settings.AUTH_MODE
    old_ro = settings.PUBLIC_DEMO_READONLY
    try:
        settings.AUTH_MODE = "demo"
        settings.PUBLIC_DEMO_READONLY = True
        client = TestClient(app)

        h = client.get("/api/health")
        assert h.status_code == 200 and h.json()["public_demo_readonly"] is True

        # Anonymous simulation, optimization, sensitivity, counterfactuals, and CSV export MUST remain functional
        assert client.post("/api/v1/simulation/run", json={"scenario_id": "flood", "region": "bhimavaram", "time_hour": 0}).status_code == 200
        assert client.post("/api/v1/optimizer/solve?scenario_id=flood&region=bhimavaram").status_code == 200
        assert client.post("/api/v1/optimizer/counterfactuals?scenario_id=flood&region=bhimavaram").status_code == 200
        assert client.post("/api/v1/simulation/sensitivity", json={"scenario_id": "flood", "region": "bhimavaram", "steps_per_parameter": 2}).status_code == 200
        assert client.get("/api/v1/export/report/csv?scenario_id=flood&region=bhimavaram").status_code == 200

        # Persistent DB mutations & privilege escalation MUST be blocked (403)
        assert client.post("/api/v1/assets/pwr-4/fault").status_code == 403
        assert client.post("/api/v1/assets/pwr-4/repair").status_code == 403
        assert client.post("/api/v1/auth/demo-token", json={"role": "district_operator", "username": "probe"}).status_code == 403
        assert client.post("/api/v1/auth/demo-token", json={"role": "system_admin", "username": "probe"}).status_code == 403
        assert client.post("/api/v1/auth/demo-token", json={"role": "readonly_analyst", "username": "probe"}).status_code == 200
    finally:
        settings.AUTH_MODE = old_auth
        settings.PUBLIC_DEMO_READONLY = old_ro








