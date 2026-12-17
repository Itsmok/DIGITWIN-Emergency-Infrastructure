# DIGITWIN – Executive Summary for APSDMA Technical Evaluation

> **Status:** Experimental Decision-Support & Simulation Prototype (Synthetic Demonstration Data)  
> **Prepared For:** Technical Evaluation by the Andhra Pradesh State Disaster Management Authority (APSDMA), Government of Andhra Pradesh

---

## 1. Problem Statement
During Bay of Bengal tropical cyclones, riverine floods along the Godavari/Krishna basins, and severe grid disturbances, critical municipal lifelines fail as interconnected systems rather than isolated facilities:
- Electrical substation inundation disables potable water treatment plants and pumping stations.
- Cellular towers and dispatch exchanges exhaust battery backups within hours, severing public emergency alerts.
- Referral hospitals lose primary grid feeds and clean water pressure, shifting to finite diesel generator reserves.
- Flooded or debris-blocked bridges block repair teams and heavy machinery from restoring damaged utilities.

Conventional spreadsheets and single-department dashboards cannot trace cross-sector cascading failures or evaluate crew dispatch bottlenecks under scarce repair equipment constraints.

---

## 2. Proposed Solution: DIGITWIN
**DIGITWIN (Digital Twin for Emergency Infrastructure and Disaster Resilience)** is a geospatial decision-support prototype built to model cross-sector infrastructure dependencies, execute repeatable hourly disaster cascade simulations, and recommend prioritized crew/equipment restoration queues.

### Core Capabilities Implemented
1. **GIS Infrastructure Command Dashboard:** Interactive Leaflet mapping (local offline vendor libraries + Esri Dark/OSM Street/Satellite/Topo overlays) with strict regional bounding isolation across demonstration regions (**Bhimavaram: 22 assets**, **Palakollu: 10 assets**, and **Kaza: 0-asset diagnostic empty-state handling**).
2. **Directed Dependency Graph Cascade Engine:** Built in NetworkX (`app/core/graph_engine.py`) with dual-feed redundancy, separation of utility feeders vs road-access dependencies, bounded fixed-point convergence for bidirectional feedback loops, partial degradation tiers (`100%`, `85%`, `80%`, `75%`, `65%`, `50%`, `0%`), and hourly battery/fuel reserve countdowns ($T+0\text{h}$ to $T+24\text{h}$).
3. **Resource-Constrained Recovery Optimizer:** Formulates crew dispatch across 6 resource vectors (`Teams`, `Technicians`, `Vehicles`, `Heavy Equipment`, `Dewatering Pumps`, `Mobile Generators`), shift window limits, and bridge-clearance precedence using **Google OR-Tools MIP (SCIP/CBC)** when available and a transparent weighted greedy heuristic fallback otherwise (`app/core/optimizer.py`).
4. **Security, Auditability & Data Readiness:** Includes PBKDF2-HMAC-SHA256 authentication, HMAC-SHA256 Bearer tokens with `jti` revocation, 5-role backend RBAC enforcement, append-only SQLite trigger-protected audit logging (`audit_logs`), per-account brute-force locking & per-IP rate limiting, GeoJSON/CSV spatial ingestion validation (`app/core/gis_ingestion.py`), and PostgreSQL/PostGIS pilot migration scripts (`app/migrations/`).

---

## 3. Relevance to Andhra Pradesh Disaster Management
- **Coastal Cyclone Preparedness:** Demonstrates wind shear impact (`cat1`, `cat3`, `cat4`), configurable storm surge reach (`8–20+ km`), arterial bridge access blockage, and hospital backup depletion timelines.
- **Multi-Department Coordination:** Explicitly visualizes upstream/downstream dependencies connecting energy (`PWR`), drinking water (`WTR`), medical/trauma (`MED`), telecom (`TEL`), and road transport (`TRN`).
- **Authorized Data Extensibility:** Designed with EPSG:4326 spatial ingestion interfaces ready to ingest authorized APSDMA, APTRANSCO/DISCOM, Municipal Water, Medical, and R&B datasets without altering core simulation code.

---

## 4. Proposed Controlled Pilot Scope
DIGITWIN is **not** presented as an approved production system or live early-warning authority. We propose a **6-phase controlled institutional pilot** (detailed in `APSDMA_PILOT_PROPOSAL.md`) starting with technical evaluation, authorized department dataset onboarding for 1–2 West Godavari mandals/municipalities, retrospective tabletop calibration against documented past hazard events, and formal security auditing prior to any operational decision.
