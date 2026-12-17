# DIGITWIN – Testing, Verification & Performance Validation Report

All checks listed below were executed cleanly on branch `apsdma-readiness` with actual measured outputs recorded transparently. Items blocked by host OS constraints are separated explicitly.

---

## 1. Automated Backend, Security, GIS & Math Test Suite (`pytest`)
- **Command:** `pytest tests/test_digitwin.py -v`
- **Result:** **18 Passed, 0 Failed, 0 Skipped** (`2.14s` post-DAG fix)
- **Verified Coverage:**
  1. GIS coordinate bounds & regional counts (`22` Bhimavaram, `10` Palakollu).
  2. Strict regional filtering isolation (`bhimavaram`, `palakollu`, `empty`).
  3. Flood cascade propagation (`resilience < 100%`, downstream WTR/MED impact).
  4. Simulation reset baseline restoration (`100%` operational at `T+0h`).
  5. Recovery optimizer multi-resource allocation bounds (`allocated <= available`).
  6. Cyclone severity (`cat1..cat4`), storm surge (`>= 18 km`), & bridge blockage (`trn-3` access edge).
  7. FastAPI REST health, assets, scenarios, simulation, optimizer, & CSV endpoints.
  8. Palakollu regional Flood/Cyclone/Grid Trip scenarios & empty Kaza `0.0%` handling.
  9. `/api/v1/simulation/step` (+1h clamped `0..24`) & `/api/v1/simulation/reset`.
  10. Bridge access precedence & dynamic 4-strategy comparison differences.
  11. Printable HTML report rendering with local `/vendor/tailwind.min.js` & APSDMA disclaimer.
  12. Topology DAG integrity (`is_dag=True`, `cycles=0`, `isolated_nodes=[]`) & infinite-loop safety on injected cycles.
  13. Simulation repeatability & independent algebraic verification of resilience score.
  14. Invalid input rejection (`422` on out-of-bounds `time_hour` and invalid strategy strings) & `0`-team infeasible optimization.
  15. Multi-session isolation (`custom_incidents` in Session A do not leak into Session B).
  16. Security regression: PBKDF2-HMAC-SHA256 verification, tampered token `401`, `readonly_analyst` RBAC `403` blocks, `strict` mode `401`/`403`, audit log entries (`LOGIN`), and `nosniff`/`DENY` headers.
  17. AP GIS GeoJSON/CSV ingestion validation (`EPSG:4326` CRS enforcement, duplicate ID rejection, provenance registration, isolated feature storage).
  18. CSV formula injection prefix neutralization (`=`, `+`, `-`, `@`).

---

## 2. Frontend Syntax, Contract & Client Engine Checks
- **JavaScript Syntax (`node --check js/app.js`):** Passed (`0` errors).
- **DOM & Route Contract Verification (`qa_check.py`):** **38/38** inline HTML event handlers present in JS, **0** missing element IDs across `96` lookups, and **17/17** GET routes returning HTTP `200 OK`.
- **Headless Client Engine Verification (`qa_js_engine.js`):** Verified in-browser fallback execution across Bhimavaram Flood (`22` assets, `3` down), Palakollu Flood (`10` assets, `2` down), Cyclone `T+2h`, custom incident submission, Kaza empty state (`0`), and reset.

---

## 3. Live Desktop & Mobile Browser QA (`http://localhost:8000`)
- Verified across desktop (`1440x900`) and mobile (`390x844`) viewports against live Uvicorn/FastAPI (`0` console errors, `0` uncaught exceptions, `0` failed requests `>= 400`).
- Five responsive/layout/PDF-export bugs discovered during initial browser QA (`selectScenarioPreset` horizontal overlap on desktop, mobile `Report` button clipping past `390px`, mobile `Report Incident` overlap with Leaflet zoom, mobile sidebar left offset, and `Print / PDF` button target) were fixed, mirrored to `static/`, re-verified with bounding-box checks in the live browser, and committed (`d8e3ba7`).

---

## 4. Measured Performance & Concurrency Benchmarks (`scripts/benchmark_load.py`)
Executed directly via `python scripts/benchmark_load.py` on this Windows host (heuristic optimizer fallback active):

| Benchmark Case | Simulation Latency | Optimizer Latency | Peak Traced Mem | Status |
| :--- | :---: | :---: | :---: | :--- |
| **22 nodes (Bhimavaram seed)** | `7.24 ms` | `7.02 ms` | `0.11 MB` | Passed (`resilience=62.6%`) |
| **100 nodes (Synthetic district)** | `21.04 ms` | `64.19 ms` | `0.57 MB` | Passed |
| **500 nodes (Synthetic multi-mandal)** | `104.73 ms` | `393.00 ms` | `2.75 MB` | Passed |
| **12 Concurrent API Workers (36 reqs)** | `p50=93.35 ms` | `p95=175.48 ms` | Wall: `370.6 ms` | **36/36 HTTP 200** (Zero SQLite lock errors) |

---

## 5. Blockers, Skipped Environments & Known Limitations
1. **Docker & Linux OR-Tools CBC Execution (`NOT EXECUTED ON THIS HOST`):** `docker` CLI and WSL (`Wsl/E_ACCESSDENIED`) are unavailable in this Windows sandbox, so container builds and native Linux `CBC` branch-and-bound execution are **not** claimed as runtime-verified here.
2. **Windows Application Control Policy:** Native `.pyd`/`.dll` binaries in `ortools` (`[WinError 4551]`) and SQLAlchemy Cython extensions (`_collections_cy`) are blocked on this Windows workstation; guarded cleanly so FastAPI uses transparent heuristic fallback and `sqlite3` WAL operations unaffected.
3. **Real-World Calibration Pending:** Output numbers have not been validated against historical APSDMA cyclone/flood outage logs (scheduled for Pilot Phase 4).
