"""
DIGITWIN: Repeatable Reliability, Scalability & Concurrency Benchmark Script
Measures real execution timings, memory usage, synthetic large-graph scaling,
and multi-threaded ASGI request behavior against TestClient.
Does not fabricate numbers; prints actual measured metrics on this machine.
"""

import os
import sys
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from app.core.graph_engine import CascadeSimulationEngine
from app.core.optimizer import RecoveryOptimizer
from app.seed_data import SEED_ASSETS, SEED_EDGES
from main import app


def generate_synthetic_network(num_nodes: int):
    sectors = ["PWR", "WTR", "MED", "TEL", "TRN"]
    assets = []
    edges = []
    for i in range(num_nodes):
        sec = sectors[i % len(sectors)]
        assets.append({
            "id": f"bench-{i}",
            "name": f"[BENCH] Asset {i}",
            "sector": sec,
            "lat": 16.45 + (i % 40) * 0.005,
            "lng": 81.45 + (i // 40) * 0.005,
            "region": "benchmark",
            "status": "operational",
            "operational_capacity": 100.0,
            "criticality": (i % 5) + 1,
            "backup_cap_hours": 3 if i % 2 == 0 else 0,
            "backup_hours_left": 3 if i % 2 == 0 else 0,
            "repair_time_hrs": 2 + (i % 6),
            "repair_cost": 25 + (i % 5) * 15,
        })
        if i > 0:
            edges.append({
                "from_asset_id": f"bench-{i // 3}",
                "to_asset_id": f"bench-{i}",
                "dependency_type": "primary_feed" if i % 7 != 0 else "road_access",
                "weight": 1.0,
            })
    return assets, edges


def bench_graph_scaling():
    print("=== 1. GRAPH & OPTIMIZER SCALING BENCHMARK ===")
    for label, assets, edges, shocks in [
        ("22 nodes (Bhimavaram seed)", [a for a in SEED_ASSETS if a["region"] == "bhimavaram"], SEED_EDGES, ["pwr-1", "wtr-1", "wtr-5"]),
        ("100 nodes (Synthetic district)", *generate_synthetic_network(100), ["bench-0", "bench-1", "bench-2"]),
        ("500 nodes (Synthetic multi-mandal)", *generate_synthetic_network(500), ["bench-0", "bench-1", "bench-2", "bench-3", "bench-4"]),
    ]:
        tracemalloc.start()
        t0 = time.perf_counter()
        engine = CascadeSimulationEngine(assets, edges)
        sim_res = engine.run_simulation(initial_disrupted_ids=shocks, time_hour=4)
        t_sim = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        opt = RecoveryOptimizer(sim_res["assets"], engine)
        plan = opt.solve_recovery_plan(
            resources={"teams": 10, "techs": 24, "vehicles": 12, "heavy": 6, "pumps": 6, "generators": 6, "max_shift_hours": 24},
            strategy="bottleneck_cascade",
        )
        t_opt = (time.perf_counter() - t1) * 1000.0
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        print(
            f"{label}: sim={t_sim:.2f}ms opt={t_opt:.2f}ms "
            f"resilience={sim_res['resilience_score']}% disrupted={sim_res['disrupted_count']} "
            f"queued={plan['total_actions_queued']} peak_mem={peak_bytes / (1024 * 1024):.2f}MB"
        )


def bench_concurrent_api(workers: int = 12, requests_total: int = 36):
    print(f"\n=== 2. CONCURRENT API BENCHMARK ({workers} workers, {requests_total} requests) ===")
    with TestClient(app) as client:
        latencies = []

        def _hit(idx: int):
            t0 = time.perf_counter()
            if idx % 2 == 0:
                r = client.post(
                    "/api/v1/simulation/run",
                    json={"scenario_id": "cyclone", "region": "bhimavaram", "time_hour": idx % 12},
                )
            else:
                r = client.post("/api/v1/optimizer/solve?scenario_id=flood&region=bhimavaram&teams=6")
            dt = (time.perf_counter() - t0) * 1000.0
            return r.status_code, dt

        wall_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(_hit, range(requests_total)))
        wall_ms = (time.perf_counter() - wall_start) * 1000.0

        ok_cnt = sum(1 for code, _ in results if code == 200)
        latencies = sorted(dt for _, dt in results)
        p50 = latencies[len(latencies) // 2]
        p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
        print(
            f"Completed {ok_cnt}/{requests_total} HTTP 200 in {wall_ms:.1f}ms "
            f"(p50={p50:.2f}ms, p95={p95:.2f}ms, max={latencies[-1]:.2f}ms)"
        )


if __name__ == "__main__":
    bench_graph_scaling()
    bench_concurrent_api()
