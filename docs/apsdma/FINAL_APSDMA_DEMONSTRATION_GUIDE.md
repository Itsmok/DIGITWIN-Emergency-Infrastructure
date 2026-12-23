# DIGITWIN – Final 10-Minute APSDMA Technical Demonstration Guide

**Updated Baseline:** `feat/apsdma-phase2-scientific-validation` (`61` passing pytest checks; Ubuntu 24.04 CI verified with `PostGIS 3.4.3`, `SCIP 10.0.0`, `Cbc 2.10.12`)  
**Scope:** Structured walkthrough using **`Synthetic [DEMO]` corridors only** (`Bhimavaram: 22`, `Palakollu: 10`, `Kaza: 0`). Never represent outputs as official live APSDMA telemetry or real-world weather forecasts.

---

## 1. Quick Launch Verification
```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in Chrome/Edge (`1440x900` recommended; mobile responsive `390x844` verified). Verify `/api/health/live` (`alive`) and notice the active solver mode (`Heuristic Fallback` on Windows App Control vs `Google OR-Tools MIP SCIP/CBC` on Linux Docker).

---

## 2. Timed 10-Minute Walkthrough Script

| Timeframe | Demonstration Focus | UI Actions | Key Points to Emphasize |
| :---: | :--- | :--- | :--- |
| **0:00–1:15** | **Problem & Disclaimers** | Open `About` modal (`Mandatory Disclaimer`) and Command Drawer (`Synthetic Demo Data • Non-Operational`). | Infrastructure fails as an interdependent cascade, not siloed assets. Clearly state zero official government data or AI/ML predictions are running. |
| **1:15–2:45** | **GIS Corridors & Isolation** | Switch **Region** selector: `Bhimavaram (22)` -> `Palakollu (10)` -> `Kaza (0 Assets)` -> `Fit Assets` back on Bhimavaram. | Strict server-side district isolation prevents cross-district leakage; PostGIS `ST_Intersects` & `ST_Distance::geography` power spatial hazard intersection (`EPSG:4326`). |
| **2:45–4:30** | **Spatial Hazard & Time-Stepped Cascade** | Keep `Scenario 1: Flood` (`T+0h` -> `70% Resilience`, `13 OK | 6 Backup | 3 Down`), step clock `+1h` through `T+4h`, switch to `Scenario 2: Cat 4 Cyclone (12 km)` (`51% Resilience`), open **Dependency Graph** tab. | Per-service-class (`PWR`/`WTR`/`TEL`/`ACCESS`) N-1 redundancy ensures water pipes never mask total power failure; double-buffered propagation supports bidirectional feedback loops cleanly. |
| **4:30–6:30** | **Recovery Optimizer & Precedence** | Open **Recovery Optimizer**, compare **Bottleneck Multiplier** vs **Life-Safety First**, inspect `SCHEDULED` (`0h–8h`) vs road-blocked (`trn-3`) rows. | Closed-loop network resilience uplift splits direct vs indirect service restoration; road bridges schedule sequentially ahead of blocked substations. |
| **6:30–8:15** | **Explainable Bottlenecks (`T4.1`) & Bounded Sensitivity (`M2.4`)** | Click **`Analyze Bottlenecks`** (`T4.1`), then switch to **Impact Analytics** and click **`Run Sensitivity Sweep`** (`±20%`). | Shows deterministic leave-one-out fragility (`pwr-1 +9.4%`), `+1` marginal resource unlocks, tornado sensitivity bars, and recommendation stability across `19`–`44` scenarios (`NOT probabilities`). |
| **8:15–10:00** | **Audit Exports & Pilot Path** | Click **Executive Report** -> **`Export CSV`** (in-place download) and `Print / PDF`; review `AGENCY_DATA_REQUEST.md` & `12–16` week controlled pilot gate. | Controlled Tier 2 district pilot requires APSDC Linux/PostGIS/Redis staging, official APSDMA/DISCOM/R&B GIS onboarding via `scripts/prepare_ap_gis.py`, and empirical replay via `scripts/validate_historical.py`. |
