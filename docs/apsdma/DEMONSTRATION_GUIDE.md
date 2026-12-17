# DIGITWIN – Structured 10-Minute APSDMA Technical Demonstration Guide

## Pre-Demo Preparation (1 Minute)
1. Launch backend locally: `python main.py` (confirm `http://localhost:8000/api/health` shows `"status": "healthy"`).
2. Open `http://localhost:8000` cleanly in browser; wait 2 seconds for splash dismissal. Point out the header engine status (`NetworkX Engine` and active Solver indicator) and persistent APSDMA evaluation disclaimers.

---

## 10-Minute Walkthrough Script

### Minute 0:00–2:00 — GIS Regional Isolation & Transparency
- Point out **Central District (Bhimavaram - 22 Assets)** with flood polygon overlay and color-coded pins (green operational, amber degraded/backup, rose disrupted). Note **`74%` Grid Resilience (`12 OK | 7 Backup | 3 Down`)** under initial Flood scenario—not a hardcoded `100%`.
- Switch map basemap to **Streets** and zoom in to demonstrate street/town labeling.
- Switch region dropdown to **Palakollu Coastal (10 Assets)** (`59%` resilience) to show strict regional isolation, then switch to **Kaza / Out of Scope (0 Assets)** to demonstrate graceful empty-state diagnostic handling, and click **Switch to Bhimavaram**.

### Minute 2:00–4:30 — Field Incident Reporting & Cross-Sector Telemetry
- Click `[DEMO] Grid Substation Alpha` (`pwr-1`) or `[DEMO] Apex Multi-Specialty Hospital` (`med-1`) and open **Live Telemetry**: inspect upstream feeders, degradation %, and finite backup reserve hours.
- Click **Report Incident** → **Pick Location Interactively on Map**, click a location in Bhimavaram, enter a simulated incident (e.g., `Feeder Breaker Fault`), save, and observe live marker creation, metric recalculation, and instant telemetry selection.

### Minute 4:30–6:30 — Coastal Cyclone Simulation & Time Stepping
- Select **Scenario 2: Category 4 Cyclone + Telecom Severed**.
- Point out the **Coastal Cyclone Controls** bar: vary **Intensity** (`cat1` → `cat4`) and **Storm Surge Inundation** (`12 km` → `20 km`), noting storm-surge radius expansion and North River Bridge (`trn-3`) blockage.
- Click **+1h** repeatedly (up to `T+04:00h`–`T+05:00h`) to show battery exhaustion causing secondary cascading telecom and medical failures, then open the **Dependency Graph** tab to trace upstream/downstream pathways interactively.

### Minute 6:30–8:30 — Resource-Constrained Recovery Optimization
- Open the **Recovery Optimizer** tab (or **Resource-Aware Planner**): reduce **Repair Teams** or **Max Shift Hours** and show blocked actions updating dynamically (`Resource limit reached` or `Access restricted: Clear trn-3 first`), proving allocations never exceed available fleet quotas.
- Click across **Cascading Bottleneck Multiplier**, **Life-Safety First**, **Rapid Feasibility**, and **Balanced** comparison cards to demonstrate explicit policy trade-offs.

### Minute 8:30–10:00 — Executive Assessment Report & Technical Architecture
- Click **Executive Report** in the top bar: highlight sector-wise capacity %, fleet utilization summary, priority dispatch queue, and mandatory prototype disclaimer.
- Demonstrate **Export CSV** and **Print / PDF** (`/api/v1/export/report/html`).
- Mention `/docs` OpenAPI specification, RBAC security/audit endpoints (`/api/v1/auth/*`, `/api/v1/audit/logs`), and GIS ingestion (`/api/v1/gis/*`) ready for Phase 2 pilot data.
