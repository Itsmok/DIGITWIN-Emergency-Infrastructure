# DIGITWIN – Testing, Verification & Performance Validation Report

All checks listed below were executed cleanly on branch `apsdma-readiness` with actual measured outputs recorded transparently. Items blocked by host OS constraints are separated explicitly.

---

## 1. Automated Backend, Security, GIS & Math Test Suite (`pytest`)
- **Command:** `pytest tests/test_digitwin.py -v`
- **Result:** **26 Passed, 0 Failed, 0 Skipped** (`3.37s` on release candidate `df41ce9`)
- **Verified Coverage:**
  1–18: Core GIS counts & coordinates, region isolation, Flood/Cyclone/Grid-Trip cascades, reset, optimizer bounds, bridge precedence, CSV/HTML exports, DAG integrity, independent resilience math checks, invalid `422` inputs, multi-session isolation, PBKDF2/token/RBAC/audit logs, GIS CRS/duplicate validation, formula neutralization.
  19. Login brute-force throttling (`429 Retry-After` after 5 failures) & `/auth/logout` `jti` token revocation (`401`).
  20. Full 5-role sensitivity matrix & `RBAC_DENIED` audit log persistence.
  21. Spatial validation O($N$) latency on `2,500` collocated points (`24.0 ms`) & rejection of `> 5,000` feature uploads (`422`).
  22. Distinction between feedback cycles, self-loops, and dangling edge references (`validate_graph_integrity()`) + bidirectional `P1 <-> W1` cascade convergence.
  23. Transactional SQLite rollback verification on mid-import GIS persistence failure (`test_gis_import_failure_transaction_rollback`).
  24–26. `DIGITWIN_AUTH_MODE=strict` OpenAPI full-route sweep (`401` across all non-exempt `/api/v1/*` routes), trigger-enforced append-only `audit_logs` checks, and `POST /api/v1/gis/import/*` edge bounds.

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

## 4. Measured Performance & Concurrency Benchmarks
Executed on this Windows workstation (heuristic optimizer fallback active; SQLite WAL active):

| Benchmark Case | Measured Latency / Throughput | Peak Traced Mem | Status |
| :--- | :--- | :---: | :--- |
| **22 nodes (`benchmark_load.py`)** | `sim=10.45–13.51 ms`, `opt=17.25–22.57 ms` | `0.11 MB` | Passed (`resilience=62.6%`) |
| **100 nodes (`benchmark_load.py`)** | `sim=21.04–64.14 ms`, `opt=64.19–126.25 ms` | `0.57 MB` | Passed |
| **500 nodes (`benchmark_load.py`)** | `sim=104.73–153.79 ms`, `opt=393.00–753.18 ms` | `2.75 MB` | Passed |
| **2,500 collocated GIS features (`validate`)** | **`24.0 ms`** (after O($N$) spatial bucket fix) | — | Passed (HTTP `200`, `warnings <= 50`) |
| **12 Concurrent API Workers (36 reqs)** | `36/36 HTTP 200`, wall `372.9–527.3 ms` (`p50=112.96–143.46 ms`, `p95=208.95–246.74 ms`) | — | Passed |
| **16 Concurrent API Workers (64 reqs, profiled)** | `32/32 pairs HTTP 200`, wall `1808.5 ms`, process CPU `2328.1 ms`, `Sim p50=407.81 ms`, `Opt p50=410.22 ms` | `3.03 MB` | Passed (Bottleneck: synchronous SQLite log writes per request) |

See [FINAL_INDEPENDENT_TECHNICAL_AUDIT.md](FINAL_INDEPENDENT_TECHNICAL_AUDIT.md) for complete severity-classified adversarial findings and retest evidence.

---

## 5. Blockers, Skipped Environments & Known Limitations
1. **Docker & Linux OR-Tools CBC Execution (`NOT EXECUTED ON THIS HOST`):** `docker` CLI and WSL (`Wsl/E_ACCESSDENIED`) are unavailable in this Windows sandbox, so container builds and native Linux `CBC` branch-and-bound execution are **not** claimed as runtime-verified here.
2. **Windows Application Control Policy:** Native `.pyd`/`.dll` binaries in `ortools` (`[WinError 4551]`) and SQLAlchemy Cython extensions (`_collections_cy`) are blocked on this Windows workstation; guarded cleanly so FastAPI uses transparent heuristic fallback and `sqlite3` WAL operations unaffected.
3. **Real-World Calibration Pending:** Output numbers have not been validated against historical APSDMA cyclone/flood outage logs (scheduled for Pilot Phase 4).
