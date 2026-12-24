# DIGITWIN – APSDMA Official Technical Evaluation & Submission Dossier

**Prepared For:** Andhra Pradesh State Disaster Management Authority (APSDMA), Government of Andhra Pradesh  
**Repository:** `https://github.com/Itsmok/DIGITWIN-Emergency-Infrastructure`  
**Delivery Branch:** `feat/apsdma-public-demo-delivery` (branched cleanly from verified Phase 2 commit `7121678703ce532670489de249aa40fd756f091a`)  
**Protected Baselines Preserved:** `main` (`e9b9836`), `apsdma-readiness` (`700e439`), `feat/apsdma-pilot-readiness` (`6ce7e84`), `feat/apsdma-phase2-scientific-validation` (`7121678`).

> **OFFICIAL PROTOTYPE NOTICE:** **DIGITWIN** is an experimental, synthetic-data (`[DEMO]`) decision-support prototype. Nothing in this dossier constitutes APSDMA approval, operational certification, live SCADA/IMD integration, or calibrated real-world disaster prediction.

---

## Executive Presentation & Formal Proposal Deliverables

- **Overnight Autonomous Final Delivery Report (Verified Live):** [`OVERNIGHT_FINAL_DELIVERY_REPORT.md`](./OVERNIGHT_FINAL_DELIVERY_REPORT.md)
- **Formal APSDMA Technical Proposal (PDF, 7 pages):** [`DIGITWIN_APSDMA_Technical_Proposal.pdf`](./DIGITWIN_APSDMA_Technical_Proposal.pdf)
- **Executive Government Briefing Deck (PPTX, 12 slides):** [`DIGITWIN_APSDMA_Executive_Presentation.pptx`](./DIGITWIN_APSDMA_Executive_Presentation.pptx)

## Complete 10-Item APSDMA Submission Index

Every submission item below links directly to its validated repository deliverable without duplicating redundant documents:

| # | Required Dossier Component | Primary Document / Location | Readiness Classification & Reality Boundary |
| :---: | :--- | :--- | :--- |
| **1** | **Executive Summary** | [`FINAL_INSTITUTIONAL_READINESS_REPORT.md`](../FINAL_INSTITUTIONAL_READINESS_REPORT.md) & [`EXECUTIVE_SUMMARY.md`](../EXECUTIVE_SUMMARY.md) | **Implemented & Tested:** Dual-mode FastAPI/OR-Tools platform; explicitly framed as Tier 1 synthetic prototype |
| **2** | **Technical Proposal** | [`FULL_INSTITUTIONAL_READINESS_ROADMAP.md`](../FULL_INSTITUTIONAL_READINESS_ROADMAP.md) & [`M25_DATA_ACQUISITION_AND_CALIBRATION_REPORT.md`](../M25_DATA_ACQUISITION_AND_CALIBRATION_REPORT.md) | **Tested (Software) / External Blocked (Field Data):** Covers AP/India agency integration architecture & non-fabricated data interfaces |
| **3** | **System Architecture Document** | [`TECHNICAL_ARCHITECTURE.md`](../TECHNICAL_ARCHITECTURE.md) & [`PROJECT_STRUCTURE.md`](../../../PROJECT_STRUCTURE.md) | **Implemented & CI-Verified:** FastAPI + NetworkX + OR-Tools `SCIP 10.0.0`/`Cbc 2.10.12` + `PostGIS 3.4.3` + `Redis 7` + `Nginx 1.27` TLS |
| **4** | **Demonstration Guide** | [`FINAL_APSDMA_DEMONSTRATION_GUIDE.md`](../FINAL_APSDMA_DEMONSTRATION_GUIDE.md) | **Demonstrated:** Includes 10-minute briefing script & new UI 1-click **`APSDMA Guided Demo`** + live **`Decision Brief`** |
| **5** | **Scientific Validation & Benchmarking Report** | [`FINAL_SCIENTIFIC_VALIDATION_REPORT.md`](../FINAL_SCIENTIFIC_VALIDATION_REPORT.md) & [`FINAL_TEST_AND_BENCHMARK_REPORT.md`](../FINAL_TEST_AND_BENCHMARK_REPORT.md) | **Tested & Independently Verified:** `62/62` Windows pytest checks passed; `62/62` unique tests (`58` container + `5` host Node parity) passed on `feat/apsdma-public-demo-delivery` (`7dafd48`) Ubuntu CI ([`Run 51419522933`](https://github.com/Itsmok/DIGITWIN-Emergency-Infrastructure/actions/runs/51419522933)) |
| **6** | **Cybersecurity & Limitations Statement** | [`FINAL_SECURITY_AUDIT_REPORT.md`](../FINAL_SECURITY_AUDIT_REPORT.md), [`FINAL_KNOWN_LIMITATIONS.md`](../FINAL_KNOWN_LIMITATIONS.md), & [`FINAL_INDEPENDENT_ACCEPTANCE_AUDIT.md`](../FINAL_INDEPENDENT_ACCEPTANCE_AUDIT.md) | **Tested / External VAPT Pending:** Server-side strict RBAC, `PUBLIC_DEMO_READONLY`, fail-closed probes, explicit caveats; requires CERT-In VAPT & CSP hardening before live data |
| **7** | **Controlled District Pilot Proposal** | [`APSDMA_PILOT_PROPOSAL.md`](../APSDMA_PILOT_PROPOSAL.md), [`AGENCY_DATA_REQUEST.md`](../AGENCY_DATA_REQUEST.md), & [`PILOT_ACCEPTANCE_CHECKLIST.md`](../PILOT_ACCEPTANCE_CHECKLIST.md) | **Pending Institutional Approval:** Gated 12–16 week non-operational district shadow evaluation in 1–2 mandals |
| **8** | **Implementation Roadmap** | [`PHASE2_IMPLEMENTATION_ROADMAP.md`](../PHASE2_IMPLEMENTATION_ROADMAP.md) & [`FINAL_HANDOVER_CHECKLIST.md`](../FINAL_HANDOVER_CHECKLIST.md) | **Phases 1–2 Software Complete:** Remaining external deliverables tracked (`EXT-01`..`EXT-05`) |
| **9** | **Demonstration Screenshots** | [`screenshots/`](./screenshots/) (see Visual Evidence Gallery below) | **Demonstrated (Live Chromium `2026-12-24`):** Captured against running public read-only FastAPI server with `0` console errors |
| **10** | **Public Prototype URL & Access Instructions** | [`PUBLIC_PROTOTYPE_ACCESS.md`](./PUBLIC_PROTOTYPE_ACCESS.md), [`LIVE_RENDER_DEPLOYMENT_ACCEPTANCE_REPORT.md`](./LIVE_RENDER_DEPLOYMENT_ACCEPTANCE_REPORT.md), & [`render.yaml`](../../../render.yaml) | **LIVE & ACCEPTED (`https://digitwin-apsdma-demo.onrender.com`):** Deployed via Render Blueprint `digitwin-apsdma-demo` on `free` tier (`$0.00/mo`, ephemeral SQLite, `DIGITWIN_PUBLIC_DEMO_READONLY=true`, OR-Tools `SCIP` verified) |

*(Live Acceptance QA Evidence is recorded in [`PUBLIC_DEMO_ACCEPTANCE_TEST_REPORT.md`](./PUBLIC_DEMO_ACCEPTANCE_TEST_REPORT.md) and live Render verification in [`LIVE_RENDER_DEPLOYMENT_ACCEPTANCE_REPORT.md`](./LIVE_RENDER_DEPLOYMENT_ACCEPTANCE_REPORT.md).)*

---

## Visual Evidence Gallery (`docs/apsdma/submission/screenshots/`)

| Screen | Description | File |
| :--- | :--- | :--- |
| **1. Desktop Command Dashboard (`1440x900`)** | Persistent `SYNTHETIC [DEMO]` bar, `Public Read-Only • FastAPI` indicator, GIS Flood Inundation Polygon, `APSDMA Decision Brief (Simulated)` card, & Telemetry drawer | [`01_desktop_gis_map_decision_brief.png`](./screenshots/01_desktop_gis_map_decision_brief.png) |
| **2. Cascading Dependency Graph (`T+4h`)** | Multi-layer `PWR ➔ WTR ➔ MED ➔ TEL ➔ TRN` cascade visualization after battery reserve depletion (`58%` Resilience) | [`02_dependency_graph_cascade_t4h.png`](./screenshots/02_dependency_graph_cascade_t4h.png) |
| **3. Recovery Optimizer (`Cat-4 Cyclone`)** | Ranked repair dispatch queue, precedence windows (`SCHEDULED` vs `BLOCKED`), 6-vector resource utilization, & strategy comparison | [`03_recovery_optimizer_cyclone_cat4.png`](./screenshots/03_recovery_optimizer_cyclone_cat4.png) |
| **4. T4.1 Counterfactual Bottleneck Advisor** | Explainable leave-one-out single-node fragility rankings & `+1` marginal resource/shift unlocks (zero black-box ML) | [`04_counterfactual_bottleneck_advisor.png`](./screenshots/04_counterfactual_bottleneck_advisor.png) |
| **5. M2.4 Bounded Sensitivity Sweep** | `±20%` exploratory resilience envelope (`38.8%..67.1%`), tornado sensitivity drivers, & recovery action stability table | [`05_bounded_sensitivity_tornado.png`](./screenshots/05_bounded_sensitivity_tornado.png) |
| **6. Mobile Responsive View (`390x844`)** | Zero horizontal overflow compact mobile command bar, disclaimer banner, region selector, & interactive Leaflet GIS map | [`06_mobile_responsive_390x844.png`](./screenshots/06_mobile_responsive_390x844.png) |

---

## Strict Capability vs. Readiness Matrix

- **Validated Software Capabilities (Code + Automated Tests + Ubuntu CI):** Double-buffered cascade math (`M2.1`), `EPSG:4326` PostGIS spatial intersections/distances (`M2.2`), `OR-Tools SCIP/CBC` precedence optimization (`M2.3`), `±20%` bounded parameter sensitivity (`M2.4`), GIS workspace simulation & agency CSV/GeoJSON ETL (`M2.5`), explainable bottleneck counterfactuals (`T4.1`), fail-closed `/api/health/live` & `/ready` probes (`T5.2`), retrospective replay CLI (`T6.1`), strict RBAC/district isolation, and `DIGITWIN_PUBLIC_DEMO_READONLY` protection.
- **Synthetic Demonstration Results:** All Bhimavaram (`22` assets) and Palakollu (`10` assets) coordinates, capacities, repair costs/durations, flood polygons, cyclone paths, and tornado ranges are synthetic demonstration data.
- **Features Requiring Real Government Datasets:** Physical flood depth-damage fragility (`depth_m` vs `plinth_elevation_m`), structural wind failure thresholds (`wind_design_kmph`), authentic feeder topology from APTRANSCO/EPDCL/RWS&S/Health/DoT/R&B, real DEOC repair crew rosters, and historical calibration (`validate_historical.py`).
- **External Institutional & Operational Prerequisites:** Approved public PaaS/VPS hosting account for HTTPS public URL activation, APSDC/NIC Linux VM provisioning with CA TLS certs & KMS secret vault, non-owner PostgreSQL DB role, strict browser CSP headers, formal CERT-In VAPT closure, and APSDMA leadership pilot sanction.
