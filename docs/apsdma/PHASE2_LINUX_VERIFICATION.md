# DIGITWIN — Phase 2 Linux Validation & Solver Verification Report (M2.1 + M2.2 + M2.3)

**Target Branch:** `feat/apsdma-phase2-scientific-validation`  
**Phase 1B Isolation:** `.github/workflows/phase1b-linux-integration.yml` and Phase 1B evidence (`6ce7e84` on `feat/apsdma-pilot-readiness`) were inspected and left **100% untouched**.  
**Workflow Created:** `.github/workflows/phase2-linux-validation.yml` (`push` to `feat/apsdma-phase2-scientific-validation` and `workflow_dispatch`)  
**Verifier Created:** `scripts/verify_phase2_linux.py`  

---

## 1. Execution Status Matrix (Honest Classification)

| Validation Scope | Current Status | Where Executed / Blocker |
| :--- | :---: | :--- |
| **Local Python Regression (`tests/test_digitwin.py`)** | **PASSED** (`52 passed` locally) | Windows Python 3.11 + SQLite + Node.js (`ORTOOLS_AVAILABLE=False` due to Windows Application Control `[WinError 4551]`) |
| **Strict Fail-Closed MIP Check (`require_mip=True` / `DIGITWIN_REQUIRE_ORTOOLS=1`)** | **PASSED** (`2 failed`, exit `1` when solver absent) | Verified `RuntimeError` raised and `pytest` fails cleanly instead of falling back silently |
| **Ubuntu Docker Build (`Dockerfile` + `docker-compose.yml`)** | **PENDING PUSH APPROVAL** | Requires pushing `feat/apsdma-phase2-scientific-validation` to execute `.github/workflows/phase2-linux-validation.yml` on `ubuntu-24.04` (Docker & WSL unavailable locally on Windows) |
| **Live OR-Tools `SCIP` & `CBC` Native Solver Execution + Knapsack Trap** | **PENDING PUSH APPROVAL** | Will execute inside `ubuntu-24.04` `digitwin` container with `DIGITWIN_REQUIRE_ORTOOLS=1` (`require_mip=True`) |
| **Live SCIP vs. CBC vs. Heuristic Scenario Comparison & Precedence** | **PENDING PUSH APPROVAL** | Covered in `scripts/verify_phase2_linux.py` and `test_m23_scip_and_cbc_strict_mip_no_silent_fallback` |
| **Live PostGIS `ST_Intersects`, `ST_Distance::geography`, `ST_PointOnSurface` Equivalence** | **PENDING PUSH APPROVAL** | Covered with `DIGITWIN_REQUIRE_POSTGIS=1` & `TEST_POSTGIS_URL` pointing to `postgis/postgis:15-3.4-alpine` |
| **Host Node.js Python/JS Simulation (`70` matrices) & Optimizer Parity** | **PASSED LOCALLY / CI READY** | Verified locally via Node.js; dedicated `.ci-venv/bin/pytest -k "parity"` job runs on `ubuntu-24.04` host |

---

## 2. How Phase 2 Linux Validation Works Without Affecting Phase 1B

1. **Workflow Isolation:**
   - `.github/workflows/phase1b-linux-integration.yml` triggers only on `feat/apsdma-pilot-readiness` and was left unmodified.
   - `.github/workflows/phase2-linux-validation.yml` triggers only on `feat/apsdma-phase2-scientific-validation` (plus manual `workflow_dispatch`), uses minimal `contents: read` permissions, runs on `ubuntu-24.04`, uses ephemeral CI credentials (masked and scrubbed before artifact upload), and never touches `main`, `apsdma-readiness`, or Netlify production.
2. **Zero Silent Solver Fallback Enforcement:**
   - `RecoveryOptimizer` now supports `preferred_solver="SCIP" | "CBC"` and `require_mip=True` (also activated globally via `DIGITWIN_REQUIRE_ORTOOLS=1`).
   - Whenever `DIGITWIN_REQUIRE_ORTOOLS=1` or `require_mip=True` is set, failure to load OR-Tools or obtain a solution from the requested MIP backend raises `RuntimeError` instead of silently falling back to the greedy heuristic.
   - `test_m22_postgis_sql_contract_and_optional_live_equivalence` fails loudly if `DIGITWIN_REQUIRE_POSTGIS=1` is set without `TEST_POSTGIS_URL`.
3. **Combined Coverage Executed in CI (`phase2-linux-validation.yml`):**
   - `scripts/verify_phase2_linux.py --require-postgis`: captures `ortools` version, `SCIP` & `CBC` `SolverVersion()`, proves both solve the binary knapsack trap to `100.0` (`[0,1,1]`), proves SCIP & CBC strictly beat greedy heuristic on the synthetic `MED` vs `TEL-A+TEL-B` team trap (`120.0 > 75.0`), checks precedence (`trn-3` `0->8h` before `pwr-1` `8->14h`, 12h shift exclusion), checks infeasible (`max_shift_hours=1`, `teams=0`) and nominal (`normal`) cases, checks closed-loop net/direct/indirect resilience consistency, and checks PostGIS `ST_Intersects` / `ST_Distance::geography` / concave `ST_PointOnSurface` parity.
   - `pytest tests/test_digitwin.py -v` inside the built `digitwin` container with `DIGITWIN_REQUIRE_ORTOOLS=1`, `DIGITWIN_REQUIRE_POSTGIS=1`, and live `TEST_POSTGIS_URL`.
   - `pytest tests/test_digitwin.py -k "parity" -v` on the `ubuntu-24.04` host where `node` is installed, plus `verify_live_stack.py --phase main`.

---

## 3. Exact Push Command Required Once Explicitly Approved

*(Not executed yet in compliance with repository push restrictions.)*

```bash
git push -u origin feat/apsdma-phase2-scientific-validation
```

After pushing once, wait for the automatic `Phase 2 Scientific & Solver Linux Validation` workflow run, download `phase2-linux-validation-logs`, inspect all outputs, and update Section 1 above with observed Ubuntu solver versions, exact pytest counts, and the GitHub Actions run ID.
