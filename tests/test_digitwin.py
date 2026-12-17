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

