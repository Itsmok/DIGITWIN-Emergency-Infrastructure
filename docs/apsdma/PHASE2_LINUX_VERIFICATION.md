# DIGITWIN — Phase 2 Linux Validation & Solver Verification Report (M2.1 + M2.2 + M2.3)

**Branch:** `feat/apsdma-phase2-scientific-validation`  
**Verified Commit SHA:** `eb7b6abb627479872dbfe1da88f9780710ef7829` (`eb7b6ab`)  
**GitHub Actions Run:** `50235465214` — **PASSED** ([Run URL](https://github.com/Itsmok/DIGITWIN-Emergency-Infrastructure/actions/runs/50235465214), Artifact ID `17200170714`: `phase2-linux-validation-logs`)  
**Phase 1B Isolation:** `.github/workflows/phase1b-linux-integration.yml` and Phase 1B evidence (`6ce7e84` on `feat/apsdma-pilot-readiness`) remain untouched.

---

## 1. Execution Environment (Run `50235465214`)

- **Runner OS & Kernel:** `Ubuntu 24.04` (`Linux 7.0.0-1020-azure x86_64`, `glibc 2.41`)
- **Docker / Compose / Host Node:** `Docker 28.0.4`, `Docker Compose v2.38.2`, `Node.js v22.23.5`
- **Container Python & OR-Tools:** `Python 3.11.18`, `ortools 9.15.6755` (`require_mip=True` / `DIGITWIN_REQUIRE_ORTOOLS=1`)
- **Host Parity Python:** `Python 3.12.3` (`.ci-venv` with `Node.js v22.23.5`)
- **Verified Native MIP Solvers:**
  - **`SCIP 10.0.0 [LP solver: SoPlex 8.0.0]`** — Knapsack trap (`cap=10, w=[6,5,5], v=[61,50,50]`): `OPTIMAL`, objective `100.0`, selected `[0, 1, 1]`
  - **`Cbc 2.10.12`** — Identical knapsack trap: `OPTIMAL`, objective `100.0`, selected `[0, 1, 1]`
- **Database / Cache / Proxy Services:** `postgis/postgis:15-3.4-alpine` (`PostGIS 3.4.3`), `redis:7-alpine`, `nginx:1.27-alpine`, and `digitwin` (all 4 containers healthy; only proxy ports `80` and `443` mapped externally).

---

## 2. Verification Summary Matrix

| Validation Scope | Outcome | Evidence & Observed Counts |
| :--- | :---: | :--- |
| **SCIP (`10.0.0`) & CBC (`2.10.12`) Native Solver Execution** | **PASSED** | `verify_phase2_linux.py --require-postgis`: both solvers instantiate cleanly, solve knapsack trap (`100.0` vs greedy `61.0`), and enforce strict fail-closed rejection (`RuntimeError` raised on nonexistent solver) |
| **SCIP vs. CBC vs. Heuristic Scenario Benchmarks (`7` cases)** | **PASSED** | Exact `SCIP == CBC` objective agreement across all 7 cases; MIP strictly outperforms greedy heuristic on `5` of `7` cases |
| **Closed-Loop Uplift, Precedence & Edge Cases** | **PASSED** | Verified against independent re-simulation (`net = direct + indirect` within rounding), `trn-3` (`0->8h`) -> `pwr-1` (`8->14h`) precedence, `12h` drop, `max_shift_hours=1` / `teams=0` `INFEASIBLE_UNDER_CONSTRAINTS`, and `normal` `NOMINAL_NO_REPAIRS_NEEDED` |
| **Live PostGIS (`3.4.3`) Spatial Parity & Geometry Validity** | **PASSED** | `ST_Intersects` exact match `['pwr-1', 'wtr-1', 'wtr-5']`; max cyclone radial delta `62.476 m` (`<= 0.6%` WGS84 vs `6371 km` sphere bound, zero classification flips across `8/12/20 km`); concave `ST_PointOnSurface` strictly inside polygon (`true`) |
| **In-Container Full Pytest Suite (`DIGITWIN_REQUIRE_ORTOOLS=1`, `DIGITWIN_REQUIRE_POSTGIS=1`)** | **PASSED** | `50 passed, 2 skipped, 1 warning in 2.62s` (the `2` skipped checks require Node.js inside `python:3.11-slim` and run on the host step below) |
| **Ubuntu Host Node.js Python/JS Parity Suite** | **PASSED** | `.ci-venv/bin/pytest tests/test_digitwin.py -k "parity" -v`: `2 passed, 50 deselected in 0.81s` (`test_m21_python_javascript_engine_parity` & `test_m23_python_javascript_optimizer_parity`), zero skipped assertions (`52/52` unique tests passing across CI) |
| **Live Compose Strict Mode, Dual-Worker, Redis & Nginx TLS Smoke Check** | **PASSED** | `scripts/verify_live_stack.py --phase main --rpm-limit 120`: confirmed `auth_mode=strict`, `ortools_available=true`, PostGIS `3.4.3`, two Uvicorn worker PIDs `['10', '9']`, live SCIP optimal solve, and HTTP `429` at request `#121` |

---

## 3. SCIP vs. CBC vs. Greedy Heuristic Benchmark Results (`phase2_solver_and_postgis_report.json`)

| Case | Baseline Res | SCIP Obj | CBC Obj | Heuristic Obj | SCIP/CBC Net Gain (`Direct + Indirect`) | Heuristic Net Gain | Makespan (SCIP / Heur) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`bhm_flood_default`** | `70.0%` | `1284.0` | `1284.0` | `1284.0` | **`+30.0%`** (`21.2 + 8.8`) | `+30.0%` | `6h` / `6h` |
| **`bhm_cyc12_default`** | `51.2%` | **`1230.0`** | **`1230.0`** | `1186.0` | **`+27.6%`** (`23.5 + 4.1`) | `+25.3%` | `5h` / `5h` |
| **`bhm_cyc20_default`** | `10.6%` | **`1826.0`** | **`1826.0`** | `1393.0` | **`+25.9%`** (`25.9 + 0.0`) | `+17.6%` | `14h` / `14h` |
| **`bhm_cyc20_tight12h`** | `10.6%` | **`730.0`** | **`730.0`** | `456.0` | **`+9.4%`** (`9.4 + 0.0`) | `+4.7%` | `5h` / `8h` |
| **`bhm_cyc20_2teams`** | `10.6%` | **`543.0`** | **`543.0`** | `456.0` | **`+5.3%`** (`5.3 + 0.0`) | `+4.7%` | `5h` / `8h` |
| **`pk_flood_default`** | `52.2%` | `1815.0` | `1815.0` | `1815.0` | **`+47.8%`** (`40.2 + 7.6`) | `+47.8%` | `8h` / `8h` |
| **`synthetic_knapsack_trap`** | `0.0%` | **`120.0`** | **`120.0`** | `75.0` | **`+61.5%`** (`61.5 + 0.0`) | `+38.5%` | `4h` / `4h` |

---

## 4. Scientific & CI Adjustments Diagnosed During Live Execution

1. **WGS84 Ellipsoid (`PostGIS ::geography`) vs. Spherical Haversine (`R = 6371 km`) Tolerance (`359a8bf`):**
   - Initial CI run `50234122609` revealed a `42.03 m` (`0.25%`) distance delta on `pwr-3` (max observed across all 22 assets in run `50235465214`: **`62.476 m`**). At ~`16.5°N`, the WGS84 meridional radius of curvature (~`6340 km`) differs from the mean spherical radius (`6371 km`) by up to `~0.49%`.
   - Replaced the fixed `< 35.0 m` cap in `scripts/verify_phase2_linux.py` and `tests/test_digitwin.py` with the physically bounded ellipsoid-vs-sphere tolerance `max(25.0, 0.006 * pg_d)` (`<= 0.6%`), plus explicit boolean equality assertions verifying **zero exposure classification flips** at `8 km`, `12 km`, and `20 km` cyclone radii.
2. **In-Container Test Isolation Rate-Limit Ceiling (`eb7b6ab`):**
   - Initial CI run `50234896057` hit `429 Too Many Requests` at test #49/52 inside `TestClient(app)` because the 52-test single-IP suite issued more than `120` requests inside 2.55 seconds against the container `.env` default (`DIGITWIN_RATE_LIMIT_RPM=120`).
   - Added `-e DIGITWIN_RATE_LIMIT_RPM=2000` strictly to the ephemeral `docker compose exec -T ... pytest` step (leaving `.env` at `120` RPM so `verify_live_stack.py` Step 8 still enforces live HTTP `429` throttling at request `#121` through Nginx).

---

## 5. Remaining Limitations & Readiness Verdict

- **Remaining Scientific & Operational Limitations:**
  - All Bhimavaram (`22` assets) and Palakollu (`10` assets) coordinates, dependencies, repair durations, fleet costs, and fragility thresholds remain **synthetic planning assumptions** pending APSDMA and departmental data/engineering calibration.
  - Sensitivity/uncertainty perturbation sweeps (`±20%` bounds) are now implemented locally in **M2.4** with 1:1 Python/JS `ST_PointOnSurface` polygon scaling parity (`57` passing tests), while historical outage replay calibration remains scoped to **M2.5**.
  - Linux execution verified `M2.1–M2.3` on ephemeral GitHub-hosted Ubuntu runners; `M2.4` Ubuntu CI execution awaits push authorization, and APSDMA-hosted deployment + independent VAPT remain operational prerequisites.
- **Verdict:** **M2.1, M2.2, and M2.3 are Linux-verified** against real OR-Tools `SCIP 10.0.0`, `Cbc 2.10.12`, `PostGIS 3.4.3`, `Redis 7`, `Nginx 1.27`, and `Node.js v22.23.5` on `Ubuntu 24.04` (run `50235465214`).
- **Recommended Next Milestone:** Authorize pushing `feat/apsdma-phase2-scientific-validation` to validate **M2.4** on Ubuntu CI before starting `M2.5`.

---

## 6. M2.4 Linux Validation Preparation Status (Local Pre-Push Readiness)

- **M2.4 Implementation & Hardening Status:** Verified locally across **`57` passing tests** (`test_digitwin.py`), including exact Python vs JavaScript `ST_PointOnSurface` flood polygon scaling parity across irregular concave polygons with holes and disconnected MultiPolygons (`test_m24_irregular_concave_polygon_hole_and_multipolygon_parity`), `verify_sensitivity_m24()` in `scripts/verify_phase2_linux.py` (`SCIP` + `CBC` sensitivity envelope parity, zero-uncertainty identity, seeded batch determinism, infeasible constrained fleet check), and live Nginx HTTPS M2.4 RBAC/422/audit probes added to `.github/workflows/phase2-linux-validation.yml`.
- **Linux CI Execution Status for M2.4:** **PENDING EXPLICIT PUSH APPROVAL** — Run `50235465214` validated `eb7b6ab` (`M2.1–M2.3`); `M2.4` (`86bd466`, `2ada73f`, and polygon scaling parity) has **not** yet been pushed or executed on `ubuntu-24.04`.
- **Production Controls Preserved:** Live Compose stack remains at `DIGITWIN_AUTH_MODE=strict`, `DIGITWIN_RATE_LIMIT_RPM=120`, `DIGITWIN_REQUIRE_REDIS=true`, and `DIGITWIN_REQUIRE_ORTOOLS=1` (only the ephemeral single-IP in-container `pytest` CLI sets `DIGITWIN_RATE_LIMIT_RPM=2000` so the 57-test suite does not self-throttle in `<3s`, while `verify_live_stack.py` still enforces real HTTP `429` at request `#121`).
