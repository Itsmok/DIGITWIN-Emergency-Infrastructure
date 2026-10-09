# DIGI TWIN: Emergency Infrastructure Decision Platform

> **Predict cascading failures. Prioritize recovery.**  
> **Event:** CODE FLAYER 2.0 • **Team:** 18 • **Problem Statement:** PS-19  
> **Institution:** Vishnu Institute of Technology, Bhimavaram  

---

## ⚡ Quickstart (1-Click Run)

### Method 1: Local Python (Easiest - Ready Out of the Box)
1. Open this folder in your terminal and run:
   ```bash
   python main.py
   ```
   *(Or on Windows, simply double-click `run.bat`)*
2. Open your browser to:
   - **Interactive UI Dashboard:** [http://localhost:8000](http://localhost:8000)
   - **Interactive Swagger API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)

### Method 2: Docker / Docker Compose (Containerized with PostGIS)
```bash
docker compose up --build
```
This launches both the **FastAPI Digi Twin Engine** and a dedicated **PostgreSQL + PostGIS** database.

### Method 3: Static Web Hosting (Netlify / GitHub Pages)
Drag and drop this entire folder into [https://app.netlify.com/drop](https://app.netlify.com/drop). The dashboard automatically detects when running statically and operates with full in-browser physics and simulation.

---

## 📁 Repository Structure

```text
digital-twin-emergency-infra/
├── main.py                     # FastAPI application entrypoint (serves backend & UI)
├── requirements.txt            # Python dependencies (fastapi, uvicorn, ortools, networkx, etc.)
├── Dockerfile                  # Production container definition
├── docker-compose.yml          # Multi-container PostGIS + FastAPI stack
├── run.bat                     # Windows 1-click launcher
├── run.sh                      # Linux/Mac 1-click launcher
├── README.md                   # Complete system documentation
├── app/
│   ├── config.py               # Environment & database settings
│   ├── database.py             # SQLAlchemy session & SQLite/PostgreSQL engine
│   ├── models.py               # ORM Database models (Asset, DependencyEdge, Scenario)
│   ├── schemas.py              # Pydantic schema validation & serialization
│   ├── seed_data.py            # Initial seed data for 22 municipal assets & edges
│   ├── core/
│   │   ├── graph_engine.py     # NetworkX multi-sector dependency cascade engine
│   │   └── optimizer.py        # Google OR-Tools MIP solver for recovery dispatch
│   └── routers/
│       ├── assets.py           # CRUD & physical fault injection endpoints
│       ├── simulation.py       # Cascade simulation & time-stepping endpoints
│       ├── optimizer.py        # OR-Tools priority dispatch solver
│       └── export.py           # Incident report CSV export endpoint
└── static/                     # Frontend dashboard served at http://localhost:8000
    ├── index.html              # Digi Twin command center user interface
    ├── css/styles.css          # Dark cyber radar styling & animations
    └── js/app.js               # Connected frontend orchestrator
```

---

## 🏗️ Core Engines & Mathematics

### 1. Multi-Layer Cascade Simulation (`NetworkX`)
- Formulates infrastructure dependencies as a directed graph $G = (V, E)$.
- Evaluates time-dependent failure chains from $T+0\text{h}$ to $T+12\text{h}$.
- Simulates backup diesel generator and battery degradation curves before downstream hospitals, water plants, and telecom towers collapse.

### 2. Recovery Optimization (`Google OR-Tools`)
- Formulates emergency crew dispatch as a Mixed-Integer Linear Program (MIP):
  $$\max \sum_{i \in \text{Damaged}} \text{RestorationScore}_i \cdot x_i$$
  $$\text{subject to } \sum_{i} \text{Cost}_i \cdot x_i \le \text{Budget}$$
- Evaluates downstream multiplier benefits:
  $$\text{RestorationScore}_i = (C_i \times 15) + (D_i \times 20) + (\sum_{k \in \text{Downstream}} C_k \times 6)$$
  where $C_i$ is asset criticality ($1$ to $5$) and $D_i$ is the count of downstream dependent assets.

### 3. GIS Infrastructure Layer (`Esri ArcGIS Canvas`)
- Displays all 22 municipal infrastructure assets across **Power**, **Water**, **Healthcare**, **Telecom**, and **Transport**.
- High-contrast dark gray tactical basemap with **zero API keys** and zero usage limits.

---

## 📡 REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/assets` | Retrieve all 22 assets and current operational telemetry |
| `GET` | `/api/v1/assets/{id}` | Inspect a single node (capacity, fuel gauge, dependencies) |
| `POST` | `/api/v1/assets/{id}/fault` | Inject manual physical fault for tabletop testing |
| `POST` | `/api/v1/assets/{id}/repair` | Mark asset as repaired and restore services |
| `GET` | `/api/v1/simulation/scenarios` | List disaster presets (Flood, Cyclone, Grid Trip, Normal) |
| `POST` | `/api/v1/simulation/run` | Execute NetworkX cascade simulation for scenario & hour |
| `POST` | `/api/v1/optimizer/solve` | Execute Google OR-Tools MIP solver for ranked recovery |
| `GET` | `/api/v1/export/report/csv` | Download complete incident report as CSV |
