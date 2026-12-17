# DIGITWIN – APSDMA Controlled Institutional Pilot Proposal

## 1. Pilot Objectives & Scope
- **Goal:** Evaluate whether DIGITWIN's multi-sector dependency mapping and recovery prioritization workflows assist district emergency planning officers in analyzing cascading failures under realistic pre-monsoon and cyclone tabletop exercises.
- **Proposed Geographical Scope:** 1–2 municipalities/mandals in West Godavari District (e.g., Bhimavaram & Palakollu corridors) strictly using department-authorized infrastructure inventories.
- **Non-Goals:** DIGITWIN will **not** replace existing APSDMA SEOC/DEOC SOPs or issue unverified public warnings during the pilot.

---

## 2. Phased 6-Stage Implementation Roadmap

| Phase | Core Activities | Dependencies & Stakeholders | Deliverables & Acceptance Criteria | Est. Effort |
| :--- | :--- | :--- | :--- | :---: |
| **Phase 1: Technical Demo & Feedback** | Present prototype to APSDMA engineering & GIS teams; collect operational feature gaps. | APSDMA Technical Directorate, Software Team | Signed review minutes; prioritized department list & pilot charter. | 1–2 Weeks |
| **Phase 2: Authorized Data Onboarding** | Collect sanitized pilot GIS layers (substations, WTPs, hospitals, bridges, flood polygons); ingest via `POST /api/v1/gis/import/*`. | APSDMA GIS Team, APTRANSCO/EPDCL, CDMA, Health Dept | Validated `EPSG:4326` datasets registered with 100% coordinate/attribute provenance checks. | 3–4 Weeks |
| **Phase 3: Stage B Pilot Deployment** | Deploy Docker + PostGIS + Nginx stack with `DIGITWIN_AUTH_MODE=strict`, TLS, and 5 RBAC roles on APSDMA-approved staging server. | State IT / APSDMA Infra Team | Passing container healthcheck, Linux OR-Tools `CBC` activation verified, RBAC & audit log test sign-off. | 2 Weeks |
| **Phase 4: Historical Calibration & Validation** | Run retrospective tabletop simulations against 1–2 documented past flood/cyclone events; review cascade accuracy with domain engineers. | District Collectors' DEOC Officers, Utility & Medical Engineers | Calibration discrepancy report; adjusted backup/degradation assumptions documented cleanly. | 3–4 Weeks |
| **Phase 5: Controlled Operational Evaluation** | Shadow-mode dry runs during pre-monsoon / cyclone readiness drills; assess usability, report clarity, and security readiness. | District Response Officers, SEOC Analysts, CERT-In VAPT Auditor | Formal usability & VAPT remediation closure report; measurable qualitative & latency metrics. | 4 Weeks |
| **Phase 6: Formal Scale-Up Decision** | Formal committee review based on Phase 4–5 evidence before approving multi-district rollout or state SCADA/IMD feeds. | APSDMA Leadership & Govt of AP Approval | Formal Go / No-Go authorization; SLA, maintenance budget, and training plan. | 2 Weeks |

---

## 3. Pilot Risks & Mitigations
- **Stale/Incomplete Utility Topology:** Mitigated by mandatory Phase 2 GIS validation gates (`gis_ingestion.py`) rejecting missing/duplicate attributes and logging provenance.
- **Misinterpretation of Simulated Data:** Mitigated by persistent UI/report prototype disclaimers separating synthetic/model outputs from live alerts.
- **Cybersecurity Exposure:** Mitigated by running `DIGITWIN_AUTH_MODE=strict`, encrypted TLS proxy, role-scoped operations, and independent VAPT before onboarding sensitive official assets.

---

## 4. Training, Handover & Maintenance Plan
- **Operator Training:** 2-day hands-on DEOC/SEOC workshop covering scenario selection, map incident picking, recovery strategy trade-offs, and CSV/PDF reporting.
- **Handover Artifacts:** Complete OpenAPI docs (`/docs`), runbooks (`DEPLOYMENT_GUIDE.md`), PostgreSQL/PostGIS schemas (`app/migrations/`), automated `pytest` verification suite, and `backup_db.py`.
- **Ongoing Maintenance:** Monthly dependency/CVE updates (`pip-audit`), quarterly dataset synchronization per department provenance version, and weekly backup verification tests.
