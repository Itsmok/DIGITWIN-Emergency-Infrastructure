# DIGITWIN – Final Automated Test, Linux CI & Performance Benchmark Report

**Branch:** `feat/apsdma-phase2-scientific-validation`  
**Verification Date:** `2026-12-23`

---

## 1. Automated Test Suite Summary

| Environment | Command Executed | Result | Unique Passing Coverage | Notes |
| :--- | :--- | :---: | :---: | :--- |
| **Ubuntu 24.04 Linux Docker (`PostGIS 3.4.3` + `OR-Tools 9.15.6755`) — Run `51286091571` (`b7fa0e7`)** | `pytest tests/test_digitwin.py -v` (`DIGITWIN_REQUIRE_ORTOOLS=1`, `DIGITWIN_REQUIRE_POSTGIS=1`) | **PASS** | `57 passed, 4 skipped` (`4.31s`) | The `4` skipped tests (`test_m21_python_javascript_engine_parity`, `test_m23_python_javascript_optimizer_parity`, `test_m24_recommendation_robustness_and_python_javascript_sensitivity_parity`, `test_m24_irregular_concave_polygon_hole_and_multipolygon_parity`) require `node` absent in `python:3.11-slim` and execute in the host step below |
| **Ubuntu 24.04 Host `.ci-venv` (`Python 3.12.3` + `Node.js v22.23.5`) — Run `51286091571`** | `.ci-venv/bin/pytest tests/test_digitwin.py -k "parity or counterfactual" -v` | **PASS** | `5 passed` (`4.80s`) | Verified full Python/JS parity across `M2.1`, `M2.3`, `M2.4`, irregular concave/hole/MultiPolygon geometry, and `T4.1` counterfactuals → **`61/61` unique tests passed in Ubuntu CI** |
| **Live Compose HTTPS + Nginx + Redis + 2 Uvicorn Workers — Run `51284034279`** | `verify_phase2_linux.py --require-postgis` & `verify_live_stack.py --phase main --rpm-limit 120` | **PASS** | All checks passed | Verified live `SCIP 10.0.0`, `Cbc 2.10.12`, `PostGIS 3.4.3` `ST_Intersects`/`ST_Distance`/`ST_DWithin`, strict `401/403/422/200`, audit logs, worker PID rotation, Redis fail-closed & `429` at request `#121` |
| **Windows Workstation Post-QA Fix (`Python 3.11.9` + `Node.js`)** | `pytest tests/test_digitwin.py -q`, `node --check js/app.js`, `static/` SHA-256 parity | **PASS** | `61 passed` (`8.81s`) | Re-run cleanly after Phase G JS bug fixes (`useBackendAPI` -> `state.apiAvailable`) |
| **Live Evaluator Browser QA (`Chromium` against `http://127.0.0.1:8000`)** | Desktop (`1440x900`) & Mobile (`390x844`) end-to-end interactive flow | **PASS** | `0` console errors (`post-fix`) | Verified Bhimavaram/Palakollu/Kaza switching, Cyclone/Flood, Strategy Switch, T4.1 `Analyze Bottlenecks` (`HTTP 200`, `8` fragility nodes, `7` advisors), M2.4 `Run Sensitivity Sweep` (`HTTP 200`, `19 runs`, `145.36 ms`), in-place CSV download |

---

## 2. Measured Performance & Scalability Benchmarks

### 2.1 Synthetic Graph & Optimizer Scaling (`scripts/benchmark_load.py`, Windows SQLite + Heuristic)
*(Note: Measured locally on development workstation hardware; heuristic fallback active due to Windows App Control `[WinError 4551]` blocking native OR-Tools DLLs. Not an SLA projection.)*

| Network Scale | Simulation Time | Optimizer Time | Resilience | Disrupted / Queued | Peak Traced Memory |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **22 nodes (Bhimavaram seed)** | `22.21 ms` | `71.18 ms` | `57.9%` | `7` / `9` | `0.30 MB` |
| **100 nodes (Synthetic district)** | `127.99 ms` | `1067.64 ms` | `26.8%` | `73` / `86` | `1.29 MB` |
| **500 nodes (Synthetic multi-mandal)** | `773.52 ms` | `5831.91 ms` | `35.6%` | `320` / `378` | `6.71 MB` |

### 2.2 Multi-Threaded ASGI Concurrency Benchmark (`12 workers`, `36` interleaved Simulation/Optimizer HTTP requests)
- **Success Rate:** `36 / 36` HTTP `200 OK` (`0` errors)
- **Wall-Clock Total:** `765.4 ms`
- **Request Latency:** **`p50 = 203.21 ms`**, **`p95 = 416.64 ms`**, **`max = 437.48 ms`**

### 2.3 Uncertainty Sensitivity (`M2.4`) & Counterfactual (`T4.1`) Benchmarks
- **Windows Heuristic (`Bhimavaram`):**
  - `M2.4 OAT Sweep` (`19` scenarios, Cyclone `cat4 T+6h`): `2340.68 ms` (`envelope 38.8%..55.3%`)
  - `M2.4 Seeded Ensemble` (`44` scenarios, Flood `T+4h`): `6098.69 ms` (`envelope 56.8%..66.8%`)
  - `T4.1 Counterfactual Advisor` (`9` fragility nodes + `7` resource counterfactuals): `1828.99 ms` (peak traced memory `1.36 MB`)
- **Ubuntu Linux Native OR-Tools (`Run 51286091571`):**
  - `M2.4 Seeded Flood Ensemble` (`25` scenarios under native `OR-Tools` solver): **`498.51 ms`** (`envelope 56.8%..66.8%`, `makespan 5h–7h`)
  - `verify_live_stack` Browser-API Live M2.4 Sweep (`19` scenarios in local post-fix UI check): **`145.36 ms`**
