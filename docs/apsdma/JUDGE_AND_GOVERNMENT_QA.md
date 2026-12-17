# DIGITWIN – Technical Committee & Government Evaluation Q&A

---

### Q1. Are the infrastructure locations and resilience scores real Andhra Pradesh data?
**Answer:** No. Every asset ID and coordinate in Bhimavaram (`22` nodes) and Palakollu (`10` nodes) is clearly tagged `[DEMO]` and represents synthetic demonstration data. Resilience percentages and cascading failures are deterministic model outputs based on prototype rules—never real-world forecasts or official inventories. Phase 2–4 of the pilot proposal defines onboarding and calibrating authorized department GIS datasets.

---

### Q2. Why does DIGITWIN show Heuristic Knapsack on Windows instead of Google OR-Tools MIP?
**Answer:** The exact OR-Tools Mixed-Integer Linear Programming model (`pywraplp.Solver.CreateSolver("SCIP" / "CBC")`) is fully implemented in `app/core/optimizer.py`. On locked-down Windows workstations where Windows Application Control blocks unsigned native C++ `.dll` libraries (`[WinError 4551]`), DIGITWIN detects the block safely at import, avoids crashing, switches to a transparent constraint-respecting heuristic solver, and labels `solver_engine` accurately in API responses and UI headers. In unrestricted Linux/Docker deployments (`Dockerfile`), OR-Tools native CBC runs directly.

---

### Q3. How do we prevent circular dependencies from causing infinite loops or inflated impact scores?
**Answer:** We audited our seeded topology using NetworkX (`validate_graph_integrity()`), eliminated an unintended 3-node loop (`trn-2 -> trn-3 -> pwr-1`), and verified both demonstration datasets are clean DAGs with zero isolated nodes. At the same time, DIGITWIN does **not** reject real-world bidirectional feedback loops (such as a power station relying on cooling water while supplying power to pumping stations): `CascadeSimulationEngine` executes deterministic propagation bounded by `max_iterations = 30`, separating multi-node `feedback_cycles` diagnostically from invalid `self_loops` (`u -> u`) and `dangling_edges`. It also separates physical road-access links from utility feeders so bridge debris blocks crew transit without falsely blacking out connected power busbars.

---

### Q4. Can anonymous visitors tamper with infrastructure states or download audit trails in a government pilot?
**Answer:** In strict pilot configuration (`DIGITWIN_AUTH_MODE=strict`), unauthenticated callers receive HTTP `401 Unauthorized`, demo evaluation token endpoints are disabled (`403`), and backend RBAC (`require_roles`) enforces 5 permission levels: `readonly_analyst` cannot trigger fault injections, asset repairs, GIS imports, or read `audit_logs` (`403 Forbidden`). All authentication events, RBAC denials, mutations, simulations, exports, and GIS imports append records into `audit_logs`, guarded by SQLite `BEFORE UPDATE`/`BEFORE DELETE` abort triggers (note: OS root/file-system administrators can still access raw SQLite files unless migrated to hardened PostgreSQL or external WORM syslog).

---

### Q5. How can department teams load actual APSDMA, APTRANSCO, or Health GIS data without rewriting code?
**Answer:** Authorized operators (`apsdma_admin` / `system_admin` / `district_operator`) can validate and import standard `EPSG:4326` GeoJSON (`FeatureCollection`) or tabular CSV datasets directly via `POST /api/v1/gis/validate`, `/import/geojson`, and `/import/csv` (and inspect templates via `/api/v1/gis/template/*`). Imports enforce CRS verification, missing-coordinate rejection, duplicate checks, and department provenance tracking without touching demonstration baselines.

---

### Q6. Will SQLite handle multi-user concurrency, and how do we scale statewide?
**Answer:** For Stage A/B evaluation (`<=` tens of concurrent district users), SQLite runs in `WAL` mode with `busy_timeout=5000` and sustained `36/36` HTTP `200` responses across `12` concurrent workers in `370.6 ms`. For multi-district state deployment (Stage C), `app/migrations/001_postgis_schema.sql` provides the PostgreSQL 15+ / PostGIS 3.4 schema with `GIST` spatial indexes, transactional concurrency, and horizontal container scaling behind Nginx + Redis-backed rate limiting (to be wired during Phase 3).

---

### Q7. How accurate are the simulated recovery times and cost estimates?
**Answer:** Repair durations (`hours`) and costs (`$k`) in the current prototype are synthetic illustrative estimates used to demonstrate constrained scheduling behavior across 4 optimization policies. Real operational deployment requires utility engineers (APTRANSCO, Municipal Water, R&B, Medical) to calibrate resource requirements and repair effort distributions during Phase 4.

---

### Q8. What happens if internet tiles or backend servers fail during a live demonstration?
**Answer:** All CSS/UI/mapping JavaScript libraries (`Tailwind`, `Leaflet`, `Chart.js`, `Lucide`) are bundled locally under `/vendor/`, eliminating CDN/offline dependency for core UI code. If the FastAPI backend is unreachable, `js/app.js` transparently shifts to its aligned in-browser simulation and heuristic optimization fallback so demonstrations continue uninterrupted (note: external Esri/OSM map imagery tiles still require internet access unless paired with local tile caches).
