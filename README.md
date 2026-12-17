# DIGITWIN – Digital Twin for Emergency Infrastructure Decision Support

[![Python 3.11](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg)](https://fastapi.tiangolo.com/)
[![Google OR-Tools](https://img.shields.io/badge/Google%20OR--Tools-MIP%20Solver-orange.svg)](https://developers.google.com/optimization)
[![NetworkX](https://img.shields.io/badge/NetworkX-Graph%20Engine-brightgreen.svg)](https://networkx.org/)
[![Leaflet GIS](https://img.shields.io/badge/Leaflet-ArcGIS%20Canvas-green.svg)](https://leafletjs.com/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> **Prepared for Technical Evaluation by the Andhra Pradesh State Disaster Management Authority (APSDMA)**  
> **Platform Purpose:** Multi-sector cascading failure simulation and resource-constrained recovery optimization for critical municipal infrastructure.  
> **Evaluated Jurisdictions:** Central West Godavari (Bhimavaram) and Coastal Demonstration Corridor (Palakollu).

---

## ⚠️ Mandatory Evaluation & Technical Disclaimer

> [!IMPORTANT]
> **EXPERIMENTAL DECISION-SUPPORT PROTOTYPE:**  
> DIGITWIN is a technological research and decision-support prototype developed for tabletop exercises, computational stress testing, and technical evaluation by disaster management authorities. All demonstration infrastructure coordinates, asset vulnerabilities, and disaster shock fields represent **synthetic demonstration data**.  
>  
> This platform:
> - Does **NOT** issue official public civil defense warnings or evacuation orders.
> - Does **NOT** predict real-time live meteorological events without verified radar/satellite ingest.
> - Does **NOT** replace standard operational emergency procedures established by the Government of Andhra Pradesh or the National Disaster Management Authority (NDMA).
> - All simulation models, cascade propagation paths, and restoration schedules are computational approximations designed to assist human decision-makers.

---

## 1. Executive Summary & Capabilities

During severe natural hazards—such as Bay of Bengal coastal cyclones or Godavari basin riverine inundations—critical municipal services do not fail in isolation. Infrastructure lifelines are deeply interconnected:
- A flooded electrical substation knocks out power to municipal water pumping stations.
- Cellular telecom towers run on battery reserves for a few hours before dropping wireless coverage.
- Regional referral hospitals experience power degradation and shift to finite diesel generator reserves.
- Damaged bridges or flooded arterial corridors prevent emergency repair crews and heavy equipment from reaching disrupted assets.

**DIGITWIN** provides emergency commanders with a deterministic simulation digital twin that bridges this gap:
1. **Multi-Sector Topology:** Models 5 interconnected lifelines: **Power (PWR)**, **Water (WTR)**, **Healthcare (MED)**, **Telecommunications (TEL)**, and **Transportation (TRN)**.
2. **Directed Cascading Failure Engine:** Computes upstream dependency losses, multi-feed redundancy, partial operational degradation, and time-dependent battery/generator fuel depletion.
3. **Google OR-Tools MIP Optimization:** Solves a multi-resource combinatorial optimization problem to schedule repair crew dispatch under physical personnel, vehicle, pump, generator, and road transit constraints.
4. **Dual-Mode Architectural Reliability:** Runs either as a high-performance **FastAPI backend** (with SQLite/PostGIS) or as an **autonomous in-browser client** on static hosting platforms (e.g., Netlify) with zero feature loss.

---

## 2. Quickstart & Installation

DIGITWIN is designed for instant 1-click startup with zero complex configuration.

### Method 1: Local Python (Recommended)

1. Clone or extract the repository:
   ```bash
   git clone -b apsdma-readiness https://github.com/Itsmok/DIGITWIN-Emergency-Infrastructure.git
   cd DIGITWIN-Emergency-Infrastructure
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Launch the platform:
   ```bash
   python main.py
   # Or single-process (recommended in restricted Windows sandboxes / containers):
   python -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
   *(On Windows, you can simply double-click `run.bat`; on Linux/macOS, run `./run.sh`)*

4. Open your web browser:
   - **Command Center Dashboard:** [http://localhost:8000](http://localhost:8000)
   - **Interactive OpenAPI / Swagger Documentation:** [http://localhost:8000/docs](http://localhost:8000/docs)
   - **Health Check Endpoint:** [http://localhost:8000/api/health](http://localhost:8000/api/health)

---

### Method 2: Containerized Execution (Docker & Docker Compose — Linux OR-Tools MIP Enabled)

Deploy the FastAPI application container cleanly using the bundled `Dockerfile` and `docker-compose.yml` (uses Python 3.11-slim with Linux `ortools` CBC solver enabled and local SQLite persistence in `digitwin.db`):

```bash
docker compose up --build
```

- **Dashboard:** [http://localhost:8000](http://localhost:8000)
- **Verify Linux OR-Tools Activation Inside Container:**
  ```bash
  docker compose exec digitwin python -c "from app.core.optimizer import ORTOOLS_AVAILABLE; print('ORTOOLS_AVAILABLE:', ORTOOLS_AVAILABLE)"
  ```
- **Health Check:** [http://localhost:8000/api/health](http://localhost:8000/api/health) returns `"ortools_available": true` when Google OR-Tools native libraries load cleanly on Linux/Docker, and transparently falls back to `"DigiTwin Heuristic Priority Knapsack"` on restricted Windows hosts (`[WinError 4551]`).

---

### Method 3: Static Cloud Deployment (Netlify / GitHub Pages)

DIGITWIN includes an autonomous client-side fallback engine in `js/app.js`. If deployed to static hosts without a Python runtime:
- The dashboard automatically detects the lack of a backend API.
- The in-browser simulation engine runs identical topological cascade logic and knapsack recovery heuristics.
- All interactive features—GIS Leaflet mapping, 6-step cascade simulation, dependency graphs, and CSV report exports—remain fully operational.

---

## 3. Demonstration Geospatial Datasets

All demonstration assets have verified latitude and longitude coordinates placed inside valid regional bounding boxes. Demonstration assets are synthetic and clearly tagged.

### 3.1 Bhimavaram Central District (22 Demonstration Assets)
*Bounding Box:* $[16.470^\circ\text{N}, 81.440^\circ\text{E}]$ to $[16.595^\circ\text{N}, 81.545^\circ\text{E}]$ (5 PWR, 5 WTR, 4 MED, 4 TEL, 4 TRN)

| Asset ID | Asset Name | Sector | Latitude | Longitude | Criticality | Backup Fuel |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `pwr-3` | [DEMO] Thermal Power Station | Power | 16.595 | 81.440 | 5 (Critical) | 0 hrs |
| `pwr-1` | [DEMO] Grid Substation Alpha | Power | 16.570 | 81.490 | 5 (Critical) | 0 hrs |
| `pwr-4` | [DEMO] Solar/BESS Microgrid Hub | Power | 16.535 | 81.470 | 3 (Medium) | 8 hrs |
| `pwr-2` | [DEMO] Grid Substation Beta | Power | 16.495 | 81.545 | 4 (High) | 0 hrs |
| `pwr-5` | [DEMO] West Industrial Substation | Power | 16.480 | 81.450 | 3 (Medium) | 0 hrs |
| `wtr-5` | [DEMO] River Intake Sluice Gate | Water | 16.590 | 81.465 | 4 (High) | 1 hr |
| `wtr-1` | [DEMO] Central Water Treatment Plant | Water | 16.555 | 81.480 | 5 (Critical) | 3 hrs |
| `wtr-2` | [DEMO] North Booster Pumping Station | Water | 16.585 | 81.520 | 4 (High) | 2 hrs |
| `wtr-3` | [DEMO] South Water Reservoir & Tank | Water | 16.480 | 81.530 | 3 (Medium) | 6 hrs |
| `wtr-4` | [DEMO] District Potable Distribution Grid | Water | 16.520 | 81.535 | 4 (High) | 1 hr |
| `med-1` | [DEMO] Apex Multi-Specialty Hospital | Medical | 16.530 | 81.525 | 5 (Critical) | 4 hrs |
| `med-2` | [DEMO] Trauma & Dialysis Center | Medical | 16.550 | 81.540 | 4 (High) | 3 hrs |
| `med-3` | [DEMO] District Community Clinic | Medical | 16.485 | 81.520 | 3 (Medium) | 2 hrs |
| `med-4` | [DEMO] Medical Cold Storage Facility | Medical | 16.525 | 81.500 | 4 (High) | 5 hrs |
| `tel-1` | [DEMO] Central Optical Fiber Exchange | Telecom | 16.520 | 81.525 | 4 (High) | 4 hrs |
| `tel-2` | [DEMO] North Cellular Tower Alpha | Telecom | 16.565 | 81.535 | 3 (Medium) | 2 hrs |
| `tel-3` | [DEMO] South Cellular Tower Beta | Telecom | 16.470 | 81.530 | 3 (Medium) | 2 hrs |
| `tel-4` | [DEMO] Emergency Dispatch Radio Trunk | Telecom | 16.538 | 81.532 | 5 (Critical) | 6 hrs |
| `trn-1` | [DEMO] Emergency Transit Depot | Transport | 16.500 | 81.515 | 4 (High) | 2 hrs |
| `trn-2` | [DEMO] Metro Traffic Signal Control Hub | Transport | 16.540 | 81.510 | 3 (Medium) | 3 hrs |
| `trn-3` | [DEMO] North River Arterial Bridge | Transport | 16.575 | 81.505 | 4 (High) | 0 hrs |
| `trn-4` | [DEMO] Logistics Relief Yard | Transport | 16.490 | 81.540 | 3 (Medium) | 2 hrs |

---

### 3.2 Palakollu Coastal Corridor (10 Demonstration Assets)
*Bounding Box:* $[16.518^\circ\text{N}, 81.719^\circ\text{E}]$ to $[16.537^\circ\text{N}, 81.741^\circ\text{E}]$ (2 PWR, 2 WTR, 2 MED, 2 TEL, 2 TRN)

Assets:
- `pwr-pk-1`: [DEMO] Palakollu 132kV Primary Substation (`16.532, 81.724`)
- `pwr-pk-2`: [DEMO] Palakollu East Feeder Substation (`16.518, 81.738`)
- `wtr-pk-1`: [DEMO] Palakollu Water Treatment Plant (`16.526, 81.721`)
- `wtr-pk-2`: [DEMO] Palakollu Elevated Storage Reservoir (`16.535, 81.735`)
- `med-pk-1`: [DEMO] Palakollu Area Government Hospital (`16.528, 81.731`)
- `med-pk-2`: [DEMO] Palakollu Community Health Center (`16.521, 81.725`)
- `tel-pk-1`: [DEMO] Palakollu Central Telecom Exchange (`16.529, 81.728`)
- `tel-pk-2`: [DEMO] Palakollu Emergency Cellular Mast (`16.537, 81.741`)
- `trn-pk-1`: [DEMO] Palakollu RTC Transit Terminal (`16.524, 81.727`)
- `trn-pk-2`: [DEMO] Palakollu Canal Arterial Bridge (`16.531, 81.719`)

---

## 4. Algorithmic Formulation

### 4.1 Topological Cascading Failure Engine (`NetworkX`)

The infrastructure network is modeled as a directed graph $G = (V, E)$, where $V$ represents assets and $E$ represents directed dependencies $(u, v)$ indicating that asset $v$ depends on asset $u$.

#### 1. Multi-Feed Redundancy
For assets with multiple upstream power suppliers (e.g., Hospital receiving feeds from Substation Alpha and Substation Beta):
$$\text{PowerSupplied}(v) = \bigvee_{u \in \text{PowerFeeders}(v)} \text{IsOperational}(u)$$
If at least one upstream feeder is operational, the downstream node remains operational.

#### 2. Partial Operational Degradation
Unlike simplistic binary models, DIGITWIN models four discrete degradation tiers:
- **100% Operational:** Full municipal capacity.
- **65% Degraded Capacity:** Secondary feed or telecommunications lost; primary service functions under contingency protocols.
- **50% At-Risk Backup:** Main power lost; operating strictly on emergency diesel generators or battery banks.
- **0% Disrupted:** Total failure; backup exhausted or physical flood/surge destruction.

#### 3. Time-Aware Battery & Fuel Depletion
As the simulation advances by hour increments $\Delta t$:
$$\text{FuelRemaining}(v, t + \Delta t) = \max(0, \text{FuelRemaining}(v, t) - \Delta t)$$
When $\text{FuelRemaining}(v) = 0$ while upstream utility feeds remain offline, asset $v$ cascades into total failure (`status = 'disrupted'`).

#### 4. Continuous Weighted System Resilience
Resilience is computed as a criticality-weighted sum of operational capacities:
$$R(t) = \frac{\sum_{v \in V} \text{Criticality}(v) \times \text{Capacity}(v, t)}{\sum_{v \in V} \text{Criticality}(v) \times 100\%} \times 100\%$$

---

### 4.2 Combinatorial Recovery Optimization (`Google OR-Tools`)

When a disaster leaves multiple assets damaged, recovery resources are strictly limited. DIGITWIN formulates dispatch as a **Mixed-Integer Linear Program (MIP)** solved using Google OR-Tools (`pywraplp.Solver.CreateSolver('CBC')`).

#### Decision Variables
For each damaged asset $i \in \text{Damaged}$:
$$x_i \in \{0, 1\}$$
where $x_i = 1$ indicates that recovery resources are allocated to repair asset $i$.

#### Objective Function
Maximize total restored network utility:
$$\max \sum_{i \in \text{Damaged}} \text{RestorationScore}_i \cdot x_i$$
where:
$$\text{RestorationScore}_i = (\text{Crit}_i \times 15) + (\text{DownstreamCount}_i \times 20) + \sum_{k \in \text{Downstream}} (\text{Crit}_k \times 6)$$

#### Multi-Resource Vector Constraints
Restoration requires 6 distinct, independent physical resources:
1. $\sum_{i} \text{req\_teams}_i \cdot x_i \le \text{Available Teams}$
2. $\sum_{i} \text{req\_techs}_i \cdot x_i \le \text{Available Technicians}$
3. $\sum_{i} \text{req\_vehicles}_i \cdot x_i \le \text{Available Vehicles}$
4. $\sum_{i} \text{req\_heavy}_i \cdot x_i \le \text{Available Heavy Equipment}$
5. $\sum_{i} \text{req\_pumps}_i \cdot x_i \le \text{Available Dewatering Pumps}$
6. $\sum_{i} \text{req\_generators}_i \cdot x_i \le \text{Available Mobile Generators}$

#### Road Transit Feasibility
If an asset's access path crosses a damaged bridge (e.g. `trn-3`), $x_i$ is constrained to $0$ until the transportation bottleneck is repaired.

---

### 4.3 Recovery Strategy Comparison Matrix

The platform evaluates 4 distinct recovery policies to provide comparative insights for disaster commanders:

| Strategy | Algorithmic Formulation | Primary Benefit | Trade-off |
| :--- | :--- | :--- | :--- |
| **1. Cascading Bottleneck Multiplier** *(Default)* | Maximizes direct criticality plus downstream cascade multiplier (`bottleneck_cascade`). | Highest total system resilience restoration per resource allocation. | May postpone isolated tier-3 leaf nodes. |
| **2. Life-Safety First** | Prioritizes Medical (`MED`) & Water (`WTR`) lifelines above utility distribution (`life_safety`). | Protects ICU beds, dialysis, and clean potable water immediately. | Can delay clearing upstream power/transport bottlenecks. |
| **3. Rapid Feasibility** | Ranks actions by shortest duration and highest cost-efficiency (`rapid_feasibility`). | Restores maximum number of assets quickly in early hours. | Lower initial uplift on major high-capacity stations. |
| **4. Balanced Multi-Criteria** | Composite weighting balancing criticality, downstream impact, duration, and cost (`balanced`). | Steady restoration progress across multiple constraints. | Neither purely cascade-maximal nor purely speed-first. |

---

## 5. Coastal Cyclone Demonstration Scenario

Configured specifically for Andhra Pradesh coastal hazard assessments:

- **Configurable Hazard Severity:**
  - *Category 1 (120 km/h winds):* Peripheral cell tower damage and traffic signal outages.
  - *Category 3 (165 km/h winds):* High-voltage feeder lines severed, optical fiber breaks.
  - *Category 4 / Super Cyclone (215 km/h winds):* Substation Beta high-voltage tower sheared, optical fiber severed, and North River Bridge (`trn-3`) blocked by fallen debris and storm surge.
- **Storm Surge Inundation Buffers:** Configurable inland reach ($8\text{ km}$, $12\text{ km}$, $20\text{ km}$).
- **Cascading Consequences:**
  - Loss of Substation Beta causes Water Treatment to operate in degraded mode.
  - Trauma Center shifts to emergency generator power (6-hour battery countdown).
  - Debris blockage on `trn-3` cuts off repair team vehicle transit to northern infrastructure.

---

## 6. REST API Reference

| HTTP Method | Route | Parameters / Payload | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | None | System status, active solver (OR-Tools vs Heuristic), loaded asset count. |
| `GET` | `/api/v1/assets` | `?region=bhimavaram` | Retrieve all geolocated assets, status, coordinates, and telemetry. |
| `GET` | `/api/v1/assets/{id}` | Path: `id` | Inspect a specific asset's live status, dependencies, and fuel levels. |
| `POST` | `/api/v1/assets/{id}/fault` | Path: `id` | Inject a physical tabletop hazard fault onto a node. |
| `POST` | `/api/v1/assets/{id}/repair` | Path: `id` | Clear damage and restore asset to 100% capacity. |
| `GET` | `/api/v1/simulation/scenarios`| None | List available hazard scenarios (Flood, Cyclone, Grid Trip, Baseline). |
| `POST` | `/api/v1/simulation/run` | `{ scenario_id, region, time_hour, cyclone_severity, surge_radius_km }` | Execute NetworkX cascade simulation. |
| `POST` | `/api/v1/simulation/step` | `{ scenario_id, region, time_hour, delta_hours: 1 }` | Advance disaster clock by 1 hour and deplete backups. |
| `POST` | `/api/v1/simulation/reset`| `{ scenario_id, region }` | Restore T+0h baseline across active region. |
| `POST` | `/api/v1/optimizer/solve` | Query: `scenario_id`, `region`, `teams`, `techs`, `vehicles`, `heavy`, `pumps`, `generators`, `max_shift_hours`, `strategy` | Run OR-Tools MIP (or transparent heuristic fallback) dispatcher. |
| `POST` | `/api/v1/optimizer/compare`| Query: `scenario_id`, `region`, `teams`, `techs`, `vehicles`, `heavy`, `pumps`, `generators`, `max_shift_hours` | Generate trade-off comparison matrix across all 4 strategies. |
| `GET` | `/api/v1/export/report/csv` | `?scenario_id=flood&region=bhimavaram&time_hour=2` | Download complete damage & restoration data as CSV. |
| `GET` | `/api/v1/export/report/html`| `?scenario_id=flood&region=bhimavaram&time_hour=2` | View printable executive disaster assessment report. |

---

## 7. Automated Testing Suite

The codebase includes 26 automated tests validating GIS mapping, regional filtering, cascade propagation, bidirectional feedback convergence, OR-Tools/heuristic optimization, PBKDF2/HMAC RBAC enforcement, brute-force lockouts, token revocation, trigger-enforced SQLite append-only audit logs, export sanitization, and REST API health.

Run the test suite:
```bash
pytest tests/test_digitwin.py -v
```

### Test Coverage Highlights:
- `test_gis_asset_coordinates_and_count`: Verifies all 22 Bhimavaram and 10 Palakollu assets have valid coordinates within regional bounding boxes.
- `test_regional_filtering_isolation`: Validates that Bhimavaram and Palakollu asset sets remain strictly isolated.
- `test_flood_scenario_cascade_propagation`: Confirms that flood inundation of Substation Alpha drops system resilience below 100% and triggers downstream water/hospital cascades.
- `test_simulation_reset_restores_baseline`: Verifies resetting restores 100% resilience and clears all fault flags.
- `test_recovery_optimizer_resource_constraints`: Tests that the optimizer never allocates more teams or equipment than configured in resource limits.
- `test_cyclone_scenario_and_bridge_access`: Tests high-wind damage and arterial bridge debris blockage.
- `test_fastapi_rest_endpoints`: Tests HTTP responses for `/api/health`, `/api/v1/assets`, `/api/v1/simulation/run`, `/api/v1/optimizer/solve`, and CSV export.
- `test_palakollu_scenarios_and_empty_region`: Validates all Palakollu scenarios (Flood, Cyclone, Grid Trip) and empty Kaza diagnostic state (`0.0%` resilience).
- `test_simulation_step_and_reset_endpoints`: Tests `/api/v1/simulation/step` (+1h progression) and `/api/v1/simulation/reset`.
- `test_bridge_precedence_and_strategy_comparison`: Tests bridge precedence constraints and dynamic 4-strategy comparison metrics.
- `test_export_html_and_csv_sanitization`: Tests printable HTML assessment output using offline `/vendor/tailwind.min.js` and APSDMA disclaimers.

---

## 8. APSDMA Evaluator Walkthrough Guide

Follow these steps for a complete technical demonstration:

1. **GIS Asset Inspection:**
   - Select **Central District (Bhimavaram)**. Verify 22 tactical pins appear with sector color codes.
   - Switch to **Palakollu Coastal**. Verify 10 separate coastal assets appear and map zooms smoothly.
   - Switch to **Kaza / Out of Scope (Diagnostic Test)**. Verify the diagnostic overlay appears explaining no assets exist, with 1-click recovery buttons.

2. **Trigger Disaster Scenario (Cyclone Demo):**
   - In the hazard dropdown, select **Scenario 2: Category 4 Cyclone**.
   - Notice the **Coastal Cyclone Controls** bar appears. Set intensity to **Category 4 (215 km/h)**.
   - Observe immediate topological cascades: Transmission mast sheared, bridge blocked, resilience drops from 100% to ~55%.

3. **Inspect Cross-Sector Cascades:**
   - Click the **Dependency Graph** tab in the sidebar.
   - Observe the directed flow from Power to Water, Healthcare, and Telecom.
   - Notice red (disrupted) and amber (backup battery) nodes.

4. **Advance Simulation Clock:**
   - Click **+1h** on the top command bar.
   - Advance to $T+05:00\text{h}$.
   - Observe backup batteries depleting, causing secondary cascading failures in dependent medical and telecom nodes.

5. **Run Recovery Optimizer:**
   - Navigate to the **Recovery Optimizer** tab.
   - Adjust available repair resources (Teams, Technicians, Heavy Equipment, Pumps, Generators).
   - Click **Recompute Ranking** (in **Recovery Optimizer**) or **Rerun Optimizer** (in **Resource-Aware Planner**).
   - View the prioritized restoration dispatch queue with feasibility indicators.
   - Click **Compare 4 Strategies** to view the trade-off matrix.

6. **Generate Executive Report:**
   - Click **Executive Report** in the top header.
   - Review sector damage summaries, critical nodes, and the restoration queue.
   - Click **Export CSV** or **Print / PDF**.
