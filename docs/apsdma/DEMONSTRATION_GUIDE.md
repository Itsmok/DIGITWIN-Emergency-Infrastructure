# DIGITWIN – 10-Minute APSDMA Technical Demonstration Script

**Frozen Code Baseline:** `apsdma-readiness` (`df41ce9`)  
**Scope:** External technical walkthrough using **synthetic `[DEMO]` data only** (no live government telemetry or SCADA feeds connected).

---

## Pre-Demo Clean Launch Verification (Before Session)
1. Boot the backend from a clean environment (automatically creates and seeds a fresh SQLite WAL database if absent):
   ```bash
   python -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
   *(Or run `python main.py` for local reload mode; static mode also runs offline via `js/app.js` if `/api/health` is unreachable.)*
2. Confirm health check: `GET http://localhost:8000/api/health` returns `"status": "healthy"`.
3. Open `http://localhost:8000` in browser; wait ~2 seconds for splash dismissal. Verify `Simulated Telemetry`, `Synthetic Demo Data • Non-Operational`, and active Solver badge (`Heuristic Knapsack (API)` on restricted Windows or `Google OR-Tools MIP (API)` on Linux/Docker).

---

## Timed 10-Minute Script

### Minute 0:00–1:15 — 1. Problem & Motivation
- **Talking Points:**
  - During coastal cyclones and Godavari/Krishna riverine floods, municipal infrastructure fails as an **interconnected network**, not isolated silos.
  - Electrical substation trips knock out potable water pumping and cellular towers; exhausted batteries isolate hospitals; flooded arterial bridges delay repair trucks.
  - Conventional department spreadsheets miss downstream blast radius and crew-allocation bottlenecks. DIGITWIN models these cross-sector links for tabletop preparedness.

### Minute 1:15–2:30 — 2. System Architecture & Honest Disclaimers
- **Demo Action:** Point out top header badges (`APSDMA PROTOTYPE`, solver/engine mode), open sidebar (`APSDMA Technical Prototype / Synthetic Demo Data • Non-Operational`), and briefly click **About** to show the Mandatory Disclaimer box.
- **Talking Points:**
  - Dual-mode architecture: Python/FastAPI backend (`NetworkX` graph engine, `Google OR-Tools` MIP with transparent heuristic fallback, `SQLite WAL`, 5-role backend RBAC, append-only `audit_logs`, `/api/v1/gis/*` GeoJSON/CSV validator) paired with an autonomous static browser fallback (`js/app.js` + local `/vendor/` bundles).
  - Emphasize clearly: **all coordinates, capacities, and shocks shown today are synthetic `[DEMO]` baselines**—never real-world forecasts or live APSDMA feeds.

### Minute 2:30–3:45 — 3. Bhimavaram Infrastructure Scenario & GIS Isolation
- **Demo Action:** Keep region on **Central District (Bhimavaram - 22 Assets)** (`5 PWR`, `5 WTR`, `4 MED`, `4 TEL`, `4 TRN`). Switch basemap briefly to **Streets**, zoom in to confirm road/town labels, click **Fit Assets**, then switch to **Palakollu Coastal (10 Assets)** and **Kaza / Out of Scope (0 Assets)** and return to **Bhimavaram**.
- **Talking Points:**
  - Strict region bounding-box isolation guarantees Palakollu and Bhimavaram networks never bleed into one another, while empty regions render an explicit non-silent diagnostic overlay.

### Minute 3:45–5:15 — 4. Flood & Coastal Cyclone Simulation
- **Demo Action:** Confirm initial **Scenario 1: Riverine Flood** displays **`74%` Resilience (`12 OK | 7 Backup | 3 Down`)**—not a hardcoded `100%`. Switch to **Scenario 2: Category 4 Cyclone + Telecom Severed** (`60.1%` at `T+2h` default / vary **Intensity** `cat1`→`cat4` and **Storm Surge Inundation** `12 km`→`20 km` in **Coastal Cyclone Controls**).
- **Talking Points:**
  - Changing scenarios clears previous shocks cleanly before initializing wind shear on `pwr-2`, fiber cut on `tel-1`, and storm-surge bridge debris blocking `trn-3`.
  - Optionally click **Report Incident** → **Pick Location Interactively on Map** to inject a custom simulated fault node and verify live map/metric updates.

### Minute 5:15–6:45 — 5. Cascading Infrastructure Failure
- **Demo Action:** Click **+1h** on the command bar to step from `T+00:00h` to `T+04:00h`–`T+05:00h`. Open the **Dependency Graph** tab and click any red/amber node (e.g., `pwr-1` or `med-1`) to inspect **Simulated Telemetry** on the right drawer.
- **Talking Points:**
  - Watch backup battery reserves deplete hour-by-hour (`50% At-Risk` → `0% Disrupted` once `backup_hours_left == 0`).
  - Point out partial degradation tiers (`65%` multi-feed fallback, `80%` upstream degradation, `85%` logistics impairment) and explicit root-cause text (`failure_reason`) vs transport access links (`trn-3 -> pwr-1`).

### Minute 6:45–7:45 — 6. Response Prioritization
- **Demo Action:** Open **Recovery Optimizer (OR-Tools)** (and note the score formula card) and scroll to the **Strategy Comparison** cards (`Cascading Bottleneck Multiplier`, `Life-Safety First`, `Rapid Feasibility`, `Balanced`).
- **Talking Points:**
  - Explain how restoration ranking weights direct asset criticality, downstream beneficiary count, and summed downstream severity—allowing commanders to compare life-safety (ICU/water first) against bottleneck-first network restoration.

### Minute 7:45–9:00 — 7. Resource Allocation & Recovery Optimization
- **Demo Action:** Open **Resource-Aware Planner** (or use **Recovery Optimizer**): reduce **Emergency Repair Teams** from `6` to `2` or lower **Max Recovery Window (hrs)**, then click **Rerun Optimizer**. Click **Executive Report** in header and show **Export CSV** / **Print / PDF**.
- **Talking Points:**
  - Point out hard constraint enforcement (`allocated <= available` across all 6 resource vectors: Teams, Techs, Vehicles, Heavy Equipment, Dewatering Pumps, Generators), shift window caps, and bridge-access blocking (`Access restricted: Clear trn-3 first` on inland/northern nodes).

### Minute 9:00–10:00 — 8. Results, Limitations & Controlled Pilot Proposal
- **Talking Points:**
  - **What is verified today:** Deterministic `22`-node/`10`-node topology math (`26/26` pytest checks passing on frozen backend code baseline `df41ce9`), desktop/mobile UI checks, and clean-environment startup.
  - **Current honest limitations:** Synthetic `[DEMO]` assets, uncalibrated synthetic repair hours/costs, heuristic optimizer active under Windows native DLL policy (`OR-Tools CBC` targets Stage B Linux Docker), SQLite WAL persistence pending PostGIS repository adapter wiring, and zero external VAPT audit yet.
  - **Next step proposed (`APSDMA_PILOT_PROPOSAL.md`):** A gated **12–16 week** controlled pilot in 1–2 West Godavari mandals: Stage B Linux/Docker/PostGIS verification + Phase 2 sanitized agency dataset onboarding (`AGENCY_DATA_REQUEST.md`) + Phase 4 retrospective calibration against 1–2 past hazard events.
