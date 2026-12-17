# DIGITWIN – System Architecture & Project Structure

This document outlines the architectural organization, module responsibilities, computational workflows, and data pipelines of the **DIGITWIN (Digital Twin for Emergency Infrastructure Decision Support)** platform, prepared for technical evaluation by the **Andhra Pradesh State Disaster Management Authority (APSDMA)**.

---

## 1. Directory Hierarchy

```text
DIGITWIN-Emergency-Infrastructure/
├── main.py                     # Root FastAPI application entrypoint (API, middlewares, static server)
├── requirements.txt            # Python dependencies (FastAPI, OR-Tools, NetworkX, etc.)
├── Dockerfile                  # Container build specification with Python 3.11-slim (OR-Tools Linux)
├── docker-compose.yml          # Multi-container orchestration (FastAPI + PostGIS + Nginx pilot profiles)
├── .env.example                # Environment variable template (secrets excluded from Git)
├── deploy/                     # Reverse proxy / TLS staging configuration (nginx.conf)
├── run.bat                     # Windows 1-click launcher script
├── run.sh                      # Unix/Linux/macOS 1-click launcher script
├── README.md                   # Comprehensive technical documentation & APSDMA evaluation guide
├── PROJECT_STRUCTURE.md        # Architectural specification & component mapping (this document)
│
├── app/                        # Python Backend Application Package
│   ├── __init__.py
│   ├── config.py               # Application settings, env secrets, AUTH_MODE, CORS allowlist
│   ├── database.py             # sqlite3 WAL connection manager, trigger-enforced audit_logs, GIS/token tables
│   ├── models.py               # Reference schema documentation (ORM reference; runtime uses sqlite3)
│   ├── schemas.py              # Pydantic v2 validation models & REST API schemas
│   ├── seed_data.py            # Synthetic `[DEMO]` assets (22 Bhimavaram + 10 Palakollu) & 42 edges
│   ├── core/                   # Algorithmic, Security & GIS Validation Engines
│   │   ├── __init__.py
│   │   ├── graph_engine.py     # NetworkX directed dependency cascade & battery engine
│   │   ├── optimizer.py        # Google OR-Tools MIP solver & transparent heuristic fallback
│   │   ├── security.py         # PBKDF2-HMAC-SHA256, HMAC Bearer tokens, 5-role RBAC, lockout, rate limits
│   │   └── gis_ingestion.py    # EPSG:4326 GeoJSON/CSV parser, bounds & duplicate validator
│   ├── migrations/             # Reversible PostgreSQL/PostGIS staging DDL (001_postgis_schema.sql, 002_rollback.sql)
│   └── routers/                # REST API Routing Handlers
│       ├── __init__.py
│       ├── auth.py             # RBAC login, logout (jti revocation), demo-token (demo mode only), audit logs
│       ├── assets.py           # Asset querying, regional filtering, manual fault injection & repair
│       ├── simulation.py       # Hazard scenario execution, cascade propagation, time-stepping, topology check
│       ├── optimizer.py        # Multi-resource recovery optimization & strategy comparisons
│       ├── gis.py              # EPSG:4326 GeoJSON/CSV validation, dataset import & AP templates
│       └── export.py           # Incident assessment export (CSV formula-safe & HTML report)
│
├── scripts/                    # Operational Maintenance & Benchmarking Utilities
│   ├── backup_db.py            # Zero-downtime online SQLite WAL backup and restore CLI
│   └── benchmark_load.py       # Reproducible multi-size simulation & concurrency benchmark harness
│
├── docs/apsdma/                # Formal APSDMA Technical Evaluation & Pilot Documentation Suite
│
├── tests/                      # Automated Verification & Test Suite
│   ├── __init__.py
│   └── test_digitwin.py        # 26-test pytest suite (GIS, cascades, feedback cycles, optimizer, RBAC, REST APIs)
│
├── css/                        # Custom Stylesheets
│   └── styles.css              # Cyber-tactical command center CSS & animations
├── js/                         # Client-Side Application Core
│   └── app.js                  # Master client-side state orchestrator (dual-mode: API + local fallback)
├── vendor/                     # Local offline-safe Tailwind, Leaflet, Chart.js, Lucide bundles
├── index.html                  # Primary Single-Page Application interface
├── docs.html                   # Architecture & REST API reference page
├── _redirects                  # Static edge /docs route rewrites
│
└── static/                     # Synchronized static mirror served cleanly on static hosts or FastAPI
    ├── index.html
    ├── docs.html
    ├── _redirects
    ├── css/
    │   └── styles.css
    ├── vendor/
    └── js/
        └── app.js
```

---

## 2. Module Responsibilities

### 2.1 Backend Core (`app/`)

| Module | Primary Responsibility | Key Functions / Classes |
| :--- | :--- | :--- |
| `main.py` | FastAPI application initialization, CORS middleware, API route mounting, static file serving, and automated database startup seeding. | `app`, `lifespan()`, `health_check()` |
| `app/database.py` | Runtime `sqlite3` WAL connection management, schema initialization, trigger-enforced append-only `audit_logs`, `revoked_tokens`, `users`, `gis_datasets`, and transactional GIS persistence. | `init_db()`, `db_get_all_assets()`, `db_seed_if_empty()`, `db_record_audit()` |
| `app/models.py` | Reference ORM data model definitions (PostGIS SQL DDL lives in `app/migrations/`). | `Asset`, `DependencyEdge`, `Scenario`, `SimulationLog` |
| `app/schemas.py` | Pydantic v2 validation schemas defining incoming request contracts and outgoing serialization formats. | `AssetOut`, `EdgeOut`, `SimulationRequest`, `StepRequest`, `SimulationResponse`, `ResourceConfig`, `OptimizationResponse` |
| `app/seed_data.py` | Synthetic `[DEMO]` coordinate registry for 22 Bhimavaram assets and 10 Palakollu assets, 42 edges, and initial scenarios. | `SEED_ASSETS`, `SEED_EDGES`, `SEED_SCENARIOS` |
| `app/core/graph_engine.py` | Computational graph simulation using NetworkX. Handles directed topological propagation, dual-feed redundancy, access vs utility edge separation, battery countdowns, and resilience scoring. | `CascadeSimulationEngine`, `resolve_scenario_disruptions()`, `is_access_edge()` |
| `app/core/optimizer.py` | Resource-constrained recovery scheduler using Google OR-Tools MIP (`pywraplp.Solver.CreateSolver('CBC')`) with transparent weighted greedy heuristic fallback. Solves 6 resource dimensions across 4 recovery strategies. | `RecoveryOptimizer` |
| `app/routers/assets.py` | REST endpoints for spatial asset retrieval, regional filtering, manual fault injection, and repair restoration. | `/api/v1/assets`, `/api/v1/assets/{id}`, `/api/v1/assets/{id}/fault`, `/api/v1/assets/{id}/repair` |
| `app/routers/simulation.py` | REST endpoints to trigger multi-sector disaster simulations, advance the simulation clock ($T+0\text{h}$ to $T+24\text{h}$), and reset to nominal baseline. | `/api/v1/simulation/scenarios`, `/api/v1/simulation/edges`, `/api/v1/simulation/run`, `/api/v1/simulation/step`, `/api/v1/simulation/reset` |
| `app/routers/optimizer.py` | REST endpoints to solve resource-constrained restoration plans and generate 4-strategy trade-off matrices. | `/api/v1/optimizer/solve`, `/api/v1/optimizer/compare` |
| `app/routers/export.py` | Report generation endpoints delivering CSV downloads (formula-injection sanitized) and printable HTML executive reports. | `/api/v1/export/report/csv`, `/api/v1/export/report/html` |

---

### 2.2 Frontend & Dual-Mode Orchestrator (`js/app.js` & `index.html`)

| Component | Responsibility |
| :--- | :--- |
| **Dual-Mode Execution** | Automatically probes same-origin `/api/health`. If running against FastAPI, routes calculations through backend REST endpoints. If hosted on static platforms (e.g., Netlify, GitHub Pages), seamlessly switches to client-side in-browser simulation and heuristic recovery solver with aligned logic. |
| **GIS Infrastructure Map** | Initializes Leaflet map with Esri Dark Gray Canvas basemap (with satellite and topographic toggles). Plots color-coded tactical markers based on operational status, binds popup telemetry, zooms smoothly to region bounding boxes, and overlays hazard polygons (riverine flood polygon, cyclone storm surge buffer). |
| **Dynamic Metrics Synchronization** | Eliminates static hardcoded values. Top bar metrics (Resilience %, Operational OK, Backup/At-Risk, Disrupted Down) dynamically derive from the single source-of-truth asset state. |
| **Topological Graph Visualizer** | Renders dynamic SVG cross-sector dependency lanes (Power ➔ Water ➔ Healthcare ➔ Telecom ➔ Transport), highlighting active cascade pathways and node status. |
| **Cyclone Control Panel** | Configures cyclone intensity (Category 1, 3, or 4 / Super Cyclone) and storm surge radius (8 km, 12 km, 20 km), triggering high-wind transmission damage and bridge debris blockages. |
| **Modal Dialogs** | Provides APSDMA About Modal (methodology, limitations, mandatory disclaimer), Executive Assessment Report Modal (with CSV export and print-to-PDF formatting), and Manual Fault Injection Modal. |

---

## 3. Simulation Data Flow

The simulation workflow progresses through deterministic, reproducible computational steps:

```mermaid
flowchart TD
    A["Operator Selects Scenario & Region<br>(e.g. Cyclone Cat-4 in Bhimavaram)"] --> B["Filter Infrastructure Assets<br>by Regional Bounding Box"]
    B --> C["Apply Initial Hazard Shock<br>(Direct Physical Vulnerability)"]
    C --> D["Evaluate Inundation & Wind Damage<br>(Substation Beta sheared, Bridge blocked)"]
    D --> E["Construct Directed Dependency Graph<br>G = (V, E) via NetworkX"]
    E --> F["Iterative Topological Cascade Loop<br>(Evaluate multi-feed redundancy & upstream feeders)"]
    F --> G["Degrade Dependent Assets<br>(100% → 65% → 50% → 0%)"]
    G --> H["Advance Simulation Clock (T+Δt)<br>(Decrement backup battery / diesel reserves)"]
    H --> I["Recalculate Weighted Resilience<br>R = Σ(crit × cap) / Σ(crit)"]
    I --> J["Compute Recovery Priorities<br>(Google OR-Tools MIP solver)"]
    J --> K["Update GIS Map, Graph SVG,<br>Top Bar & Telemetry Drawer"]
```

---

## 4. GIS Data Handling & Regional Isolation

1. **Demonstration Dataset Bounds:**
   - **Bhimavaram (Central District):** Bounding box $[16.470, 81.440]$ to $[16.595, 81.545]$. 22 total assets across Power (5), Water (5), Healthcare (4), Telecom (4), and Transport (4).
   - **Palakollu (Coastal Demonstration):** Bounding box $[16.518, 81.719]$ to $[16.537, 81.741]$. 10 total assets across Power (2), Water (2), Healthcare (2), Telecom (2), and Transport (2).
   - **Kaza / Out of Scope:** Diagnostic test region ($16.42, 80.60$) containing 0 assets. Displays the non-silent Diagnostic Overlay with immediate switch buttons.

2. **Regional Isolation Guarantee:**
   - Database queries filter explicitly by `WHERE region = ?`.
   - Client-side filtering ensures assets from Palakollu never appear when Bhimavaram is selected, and vice versa.
   - Map bounds automatically center and fit bounds upon region selection (`selectRegion(regionId)`).

---

## 5. Recovery Optimization & Multi-Resource Dispatch

The recovery engine formulates restoration as a constrained optimization problem:

- **Decision Variable:** $x_i \in \{0, 1\}$ representing whether repair action is dispatched to damaged asset $i$.
- **Objective:** Maximize cumulative restored service value:
  $$\max \sum_{i \in \text{Damaged}} \text{RestorationScore}_i \cdot x_i$$
- **Resource Constraints (6 Dimensions + Shift Window):**
  $$\sum_{i} \text{req\_teams}_i \cdot x_i \le \text{Available Teams}$$
  $$\sum_{i} \text{req\_techs}_i \cdot x_i \le \text{Available Technicians}$$
  $$\sum_{i} \text{req\_vehicles}_i \cdot x_i \le \text{Available Vehicles}$$
  $$\sum_{i} \text{req\_heavy}_i \cdot x_i \le \text{Available Heavy Equipment}$$
  $$\sum_{i} \text{req\_pumps}_i \cdot x_i \le \text{Available Dewatering Pumps}$$
  $$\sum_{i} \text{req\_generators}_i \cdot x_i \le \text{Available Mobile Generators}$$
- **Accessibility Constraints:** If an asset requires transit across a blocked road/bridge (e.g. `trn-3` or `trn-pk-2`), repair is marked **BLOCKED** until the transport obstacle is cleared.
- **Strategy Comparison:** Evaluates 4 distinct dispatch strategies simultaneously:
  1. *Cascading Bottleneck Multiplier* (`bottleneck_cascade`)
  2. *Life-Safety & Patient Vulnerability First* (`life_safety`)
  3. *Rapid Feasibility (Cost & Time Velocity)* (`rapid_feasibility`)
  4. *Balanced Multi-Criteria Optimization* (`balanced`)
