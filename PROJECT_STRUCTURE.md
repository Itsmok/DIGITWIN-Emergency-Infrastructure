# DIGITWIN – System Architecture & Project Structure

This document outlines the architectural organization, module responsibilities, computational workflows, and data pipelines of the **DIGITWIN (Digital Twin for Emergency Infrastructure Decision Support)** platform, prepared for technical evaluation by the **Andhra Pradesh State Disaster Management Authority (APSDMA)**.

---

## 1. Directory Hierarchy

```text
DIGITWIN-Emergency-Infrastructure/
├── main.py                     # Root FastAPI application entrypoint (API + static server)
├── requirements.txt            # Python dependencies (FastAPI, OR-Tools, NetworkX, SQLAlchemy, etc.)
├── Dockerfile                  # Container build specification with Python 3.11
├── docker-compose.yml          # Multi-container orchestration (FastAPI app + PostGIS database)
├── run.bat                     # Windows 1-click launcher script
├── run.sh                      # Unix/Linux/macOS 1-click launcher script
├── README.md                   # Comprehensive technical documentation & APSDMA evaluation guide
├── PROJECT_STRUCTURE.md        # Architectural specification & component mapping (this document)
├── digitwin.db                 # SQLite database initialized with regional demonstration assets
│
├── app/                        # Python Backend Application Package
│   ├── __init__.py
│   ├── config.py               # Application settings, database URL, CORS configurations
│   ├── database.py             # SQLAlchemy engine, session management, declarative Base
│   ├── models.py               # ORM data models (Asset, DependencyEdge, Scenario)
│   ├── schemas.py              # Pydantic v2 validation models & REST API schemas
│   ├── seed_data.py            # Geographical asset data (22 Bhimavaram + 10 Palakollu assets & edges)
│   ├── core/                   # Algorithmic & Simulation Engines
│   │   ├── __init__.py
│   │   ├── graph_engine.py     # NetworkX directed graph cascading failure & battery engine
│   │   └── optimizer.py        # Google OR-Tools MIP solver & heuristic recovery optimizer
│   └── routers/                # REST API Routing Handlers
│       ├── __init__.py
│       ├── assets.py           # Asset querying, regional filtering, manual fault injection
│       ├── simulation.py       # Hazard scenario execution, cascade propagation, time-stepping
│       ├── optimizer.py        # Multi-resource recovery optimization & strategy comparisons
│       └── export.py           # Incident assessment export (CSV download & printable HTML report)
│
├── tests/                      # Automated Verification & Test Suite
│   ├── __init__.py
│   └── test_digitwin.py        # Pytest test suite covering GIS, cascades, optimizer, REST APIs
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
| `main.py` | FastAPI application initialization, CORS middleware, API route mounting, static file serving, and automated database startup seeding. | `app`, `startup_event()` |
| `app/database.py` | Database engine creation, sessionmaker lifecycle, declarative Base definition, SQLite/PostgreSQL connection abstraction, and seed verification. | `Base`, `engine`, `SessionLocal`, `get_db()`, `init_db()` |
| `app/models.py` | SQLAlchemy declarative ORM models representing physical nodes, inter-sector links, and disaster events. | `Asset`, `DependencyEdge`, `Scenario` |
| `app/schemas.py` | Pydantic data schemas defining incoming request contracts and outgoing serialization formats. | `AssetOut`, `EdgeOut`, `SimulationRequest`, `SimulationResponse`, `ResourceConfig`, `OptimizationResponse` |
| `app/seed_data.py` | Definitive geospatial coordinate registry for 22 Bhimavaram assets and 10 Palakollu assets, edge topology, and initial scenarios. | `INITIAL_ASSETS`, `INITIAL_EDGES`, `INITIAL_SCENARIOS`, `seed_database()` |
| `app/core/graph_engine.py` | Computational graph simulation using NetworkX. Handles directed topological propagation, dual-feed power redundancy, partial operational degradation, battery countdowns, and continuous resilience calculation. | `build_infrastructure_graph()`, `simulate_cascade()`, `calculate_system_resilience()` |
| `app/core/optimizer.py` | Resource-constrained recovery scheduler using Google OR-Tools MIP (`pywraplp.Solver.CreateSolver('CBC')`) with Knapsack heuristic fallback. Solves allocation across 6 resource dimensions and evaluates 4 recovery strategies. | `solve_recovery_plan()`, `compare_recovery_strategies()`, `heuristic_recovery_plan()` |
| `app/routers/assets.py` | REST endpoints for spatial asset retrieval, regional bounding-box filtering, manual tabletop fault injection, and manual repair restoration. | `/api/v1/assets`, `/api/v1/assets/{id}`, `/api/v1/assets/{id}/fault`, `/api/v1/assets/{id}/repair` |
| `app/routers/simulation.py` | REST endpoints to trigger multi-sector disaster simulations, advance the simulation clock ($T+0\text{h}$ to $T+12\text{h}$), and reset to nominal baseline. | `/api/v1/simulation/scenarios`, `/api/v1/simulation/run`, `/api/v1/simulation/step`, `/api/v1/simulation/reset` |
| `app/routers/optimizer.py` | REST endpoints to solve resource-constrained restoration plans and generate multi-strategy comparative trade-off matrices. | `/api/v1/optimizer/solve`, `/api/v1/optimizer/compare` |
| `app/routers/export.py` | Report generation endpoints delivering downloadable CSV files and formatted printable HTML executive reports. | `/api/v1/export/report/csv`, `/api/v1/export/report/html` |

---

### 2.2 Frontend & Dual-Mode Orchestrator (`js/app.js` & `index.html`)

| Component | Responsibility |
| :--- | :--- |
| **Dual-Mode Execution** | Automatically probes `http://localhost:8000/api/health`. If running against FastAPI, routes all calculations through backend REST endpoints. If hosted on a static provider (e.g., Netlify, GitHub Pages), seamlessly switches to client-side in-browser simulation and heuristic recovery solver with identical logic. |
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
   - **Bhimavaram (Central District):** Bounding box $[16.510, 81.490]$ to $[16.565, 81.545]$. 22 total assets across Power (4), Water (4), Healthcare (4), Telecom (5), and Transport (5).
   - **Palakollu (Coastal Demonstration):** Bounding box $[16.515, 81.715]$ to $[16.545, 81.745]$. 10 total assets across Power (2), Water (2), Healthcare (2), Telecom (2), and Transport (2).
   - **Kaza / Out of Scope:** Diagnostic test region ($16.42, 80.60$) containing 0 assets. Displays the non-silent Diagnostic Overlay with immediate switch buttons.

2. **Regional Isolation Guarantee:**
   - Database queries filter explicitly by `WHERE region = :region`.
   - Client-side filtering ensures assets from Palakollu never appear when Bhimavaram is selected, and vice versa.
   - Map bounds automatically center and fit bounds upon region selection (`selectRegion(regionId)`).

---

## 5. Recovery Optimization & Multi-Resource Dispatch

The recovery engine formulates restoration as a constrained optimization problem:

- **Decision Variable:** $x_i \in \{0, 1\}$ representing whether repair action is dispatched to damaged asset $i$.
- **Objective:** Maximize cumulative restored service value:
  $$\max \sum_{i \in \text{Damaged}} \text{RestorationScore}_i \cdot x_i$$
- **Resource Constraints (6 Dimensions):**
  $$\sum_{i} \text{req\_teams}_i \cdot x_i \le \text{Available Teams}$$
  $$\sum_{i} \text{req\_techs}_i \cdot x_i \le \text{Available Technicians}$$
  $$\sum_{i} \text{req\_vehicles}_i \cdot x_i \le \text{Available Vehicles}$$
  $$\sum_{i} \text{req\_heavy}_i \cdot x_i \le \text{Available Heavy Equipment}$$
  $$\sum_{i} \text{req\_pumps}_i \cdot x_i \le \text{Available Dewatering Pumps}$$
  $$\sum_{i} \text{req\_generators}_i \cdot x_i \le \text{Available Mobile Generators}$$
- **Accessibility Constraints:** If an asset requires transit across a blocked road/bridge (e.g. `trn-3`), repair is marked **BLOCKED** until the transport obstacle is cleared.
- **Strategy Comparison:** Evaluates 4 distinct dispatch strategies simultaneously:
  1. *Balanced Multi-Resource MIP* (Google OR-Tools)
  2. *Criticality-First Heuristic*
  3. *Cost-Efficiency Heuristic*
  4. *Fast Restoration (Shortest Repair Duration)*
