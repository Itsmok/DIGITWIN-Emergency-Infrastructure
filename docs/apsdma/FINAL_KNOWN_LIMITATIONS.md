# DIGITWIN – Final Known Limitations & Honest System Boundaries

**Date:** `2026-12-23`  
**Branch:** `feat/apsdma-phase2-scientific-validation`

This register ensures transparent government technical evaluation by explicitly separating verified software behavior from uncalibrated assumptions and external blockers.

---

## 1. Scientific & Engineering Limitations
1. **Synthetic Baseline Parameters:** All `32` seeded assets (`22` Bhimavaram, `10` Palakollu), `42` dependency edges, backup autonomy hours, MTTR hours, repair costs, and fleet sizes are synthetic `[DEMO]` integers — **not APSDMA/DISCOM survey data**.
2. **Missing Physical Plinth/Wind Fragility Inputs:** While `app/core/gis_workspace.py` implements deterministic flood-depth (`depth_m - plinth_elevation_m >= flood_failure_depth_m`) and wind-gust evaluation when agency fields are present, seeded scenarios lack DEM/plinth heights and operate in explicit `exposure_only` / calibrated-scenario mode without inventing damage curves.
3. **Zero Machine Learning / Predictive Validation:** DIGITWIN executes deterministic topology propagation, PostGIS/Python geometry operations, and OR-Tools MIP/heuristic scheduling. Past-event predictive precision/recall on Andhra Pradesh cyclones (`validate_historical.py`) remains **unmeasured** pending authentic SEOC/DEOC outage logs.
4. **Uniform Hourly Backup Countdown:** Linear hourly reserve depletion (`max(0, backup_cap_hours - elapsed)`) does not dynamically adjust generator fuel burn rate under partial load or scheduled mid-event diesel tanker refueling logistics.
5. **Sensitivity Bounds Are Exploratory, Not Probabilities:** M2.4 `±20%` OAT and seeded ensembles map structural stability intervals across synthetic parameters; they must **not** be read as Monte Carlo real-world failure probabilities.

---

## 2. Software, Platform & Deployment Limitations
1. **Windows Native DLL Restriction (`[WinError 4551]`):** Windows Application Control blocks native OR-Tools C++ shared libraries locally, triggering the constraint-symmetric **Heuristic Knapsack Fallback** (explicitly labelled suboptimal in UI and API). Full mathematical optimality (`SCIP 10.0.0`, `Cbc 2.10.12`) is verified and guaranteed in the **Linux Docker container**.
2. **Missing Browser `Content-Security-Policy` (CSP) & Non-Owner DB Role Segregation:** Defensive headers (`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `HSTS`) are active, while strict `Content-Security-Policy` enforcement awaits final CDN/vendoring alignment on the pilot domain. Similarly, `audit_logs` immutability triggers (`trg_audit_logs_immutable`) require pairing with a non-owner runtime PostgreSQL role (`REVOKE UPDATE, DELETE`) + external SIEM forwarding in production.
3. **Ephemeral Staging vs. State Production Infrastructure:** Linux Docker/PostGIS/Redis/Nginx TLS execution was independently verified on ephemeral GitHub Actions Ubuntu `24.04` runners (`Run 51284034279`) with self-signed CI TLS certificates — **not** on APSDMA/APSDC bare-metal/VM hosts with official Gov/Let's Encrypt CA certs, centralized SIEM forwarding, hardware KMS, or CERT-In VAPT certification.
4. **In-Browser Fallback Telemetry:** When disconnected from FastAPI (`state.apiAvailable === false`), client-side `js/app.js` computes heuristic schedules and deterministic cascades cleanly with `<= 0.1` resilience parity, whereas persistent PostgreSQL audit logs, PostGIS spatial storage, Redis throttling, and SCIP/CBC MIP solving are server-side only.
