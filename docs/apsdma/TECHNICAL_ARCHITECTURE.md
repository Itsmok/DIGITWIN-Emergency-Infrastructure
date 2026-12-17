# DIGITWIN – Technical Architecture Specification

## 1. System Overview & Dual-Mode Design
DIGITWIN uses a modular dual-execution architecture:
1. **Backend Microservice Mode (`main.py` + `app/`):** Python 3.11 + FastAPI backend delivering NetworkX cascade simulation, Google OR-Tools CBC/SCIP MIP (or heuristic fallback), SQLite WAL persistence (with PostgreSQL/PostGIS pilot migration schemas), RBAC authentication, audit logs, and CSV/HTML executive exports.
2. **Autonomous Static Edge Mode (`js/app.js` + `vendor/`):** When deployed without a Python server (e.g., Netlify CDN or air-gapped browser bundle), `/api/health` detection transparently activates the in-browser deterministic cascade and heuristic recovery solver with identical region data and UI workflows. Supports remote backend attachment via `window.DIGITWIN_CONFIG.API_BASE_URL` or `?api=`.

---

## 2. Technology Stack

| Layer | Technology Implemented | Purpose |
| :--- | :--- | :--- |
| **API & ASGI Runtime** | FastAPI `0.162.0`, Uvicorn `0.54.0`, Pydantic `2.14.2` | Schema-validated REST endpoints (`/api/v1/*`), OpenAPI `/docs`, custom HTTP security/rate-limit middleware |
| **Simulation Engine** | NetworkX `3.6.1` (`CascadeSimulationEngine`) | Directed dependency graph traversal (DAGs & bounded feedback cycles), cycle diagnostics, battery depletion |
| **Optimization Engine** | Google OR-Tools `9.15.6755` (`pywraplp`) + Heuristic Knapsack | 0–1 MIP dispatch under 6 resource vectors, max shift hours, and bridge precedence |
| **GIS & UI Client** | Vanilla ES6 JS (`js/app.js`), Leaflet, Chart.js, TailwindCSS, Lucide | Offline-bundled `/vendor/` assets, dark/street/satellite/topo maps, SVG cascade lanes |
| **Database (Current)** | Python `sqlite3` (`WAL` mode, `busy_timeout=5000`) | Persistent seed assets, edges, scenarios, users, audit logs, GIS datasets |
| **Database (Pilot Path)** | PostgreSQL 15+ / PostGIS 3.4 SQL migrations (`app/migrations/`) | `GEOMETRY(Point/Geometry, 4326)` with `GIST` spatial indexes for district/state scale |

---

## 3. Data & Request Flow
1. **Startup:** `main.py` `lifespan()` runs `init_db()`, seeds Bhimavaram (`22` assets) & Palakollu (`10` assets) & `42` edges if empty (cleaning up unintended legacy cyclic feeder edges), and optionally loads `DIGITWIN_BOOTSTRAP_USERS_JSON`.
2. **Frontend Initialization:** `detectBackendAvailability()` probes `${API_ORIGIN}/api/health`. If healthy (`status === "healthy"`), `fetchSimulationState()` sends `POST /api/v1/simulation/run` and `POST /api/v1/optimizer/solve`; otherwise `runLocalSimulation()` executes client-side.
3. **Simulation Execution:** `resolve_scenario_disruptions()` resolves scenario + region + cyclone severity + surge radius into initial hazard shocks, merges stateless request `manual_fault_ids` / `custom_incidents`, excludes `repaired_ids`, constructs a region-scoped NetworkX DiGraph, and runs bounded fixed-point cascade propagation (`max_iterations = 30`).
4. **Audit & Telemetry:** API simulation, optimization, fault injection, login, RBAC denial, export, and GIS import events append records to `audit_logs` (protected at the SQL layer against `UPDATE`/`DELETE` via SQLite triggers; host OS file privileges remain outside database scope).

---

## 4. Module Responsibilities
- `app/config.py`: Env-driven settings (`DIGITWIN_AUTH_MODE`, ephemeral or configured `DIGITWIN_SECRET_KEY`, explicit `DIGITWIN_CORS_ORIGINS`, `RATE_LIMIT_RPM`).
- `app/core/security.py`: PBKDF2-HMAC-SHA256 salted password hashing, HMAC-SHA256 Bearer tokens, 5-role `require_roles()` RBAC dependencies, `SecurityHeadersMiddleware`, `RateLimitMiddleware`.
- `app/core/graph_engine.py`: `CascadeSimulationEngine`, `resolve_scenario_disruptions()`, `is_access_edge()`, `validate_graph_integrity()`.
- `app/core/optimizer.py`: `RecoveryOptimizer` (4 strategies: `bottleneck_cascade`, `life_safety`, `rapid_feasibility`, `balanced`).
- `app/core/gis_ingestion.py`: GeoJSON/CSV parsing, CRS `EPSG:4326` checks, AP spatial bounds warning, duplicate ID & proximity checks.
- `app/routers/`: Modular FastAPI routers (`auth.py`, `assets.py`, `simulation.py`, `optimizer.py`, `export.py`, `gis.py`).
- `app/migrations/`: Forward `001_postgis_schema.sql` and rollback `002_rollback.sql`.
