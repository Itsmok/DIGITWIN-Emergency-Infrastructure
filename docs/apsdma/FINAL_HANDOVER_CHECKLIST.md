# DIGITWIN – Final Institutional Handover & Pilot Sign-Off Checklist

**Branch Delivered:** `feat/apsdma-phase2-scientific-validation`  
**Preserved Protected References (Untouched):** `main` (`e9b9836`), `apsdma-readiness` (`700e439`), `feat/apsdma-pilot-readiness` (`6ce7e84`)

---

## 1. Software, Scientific & Security Deliverables Handed Over

| Check ID | Deliverable / Verification Gate | Status | Evidence Reference |
| :---: | :--- | :---: | :--- |
| **HO-01** | Core architecture (`FastAPI`, `PostGIS 3.4.3`, `Redis 7`, `Nginx 1.27` TLS Compose, `/api/health/live` & `/api/health/ready`) | **DONE & CI-VERIFIED** | `docker-compose.yml`, `main.py`, `app/database.py`, `Run 51284034279` |
| **HO-02** | Strict authentication, 5-role RBAC, server-side `district_scope` isolation, append-only `audit_logs`, Phase E hardening | **DONE & VERIFIED** | [`SECURITY_AUDIT_REPORT.md`](./SECURITY_AUDIT_REPORT.md), [`FINAL_SECURITY_AUDIT_REPORT.md`](./FINAL_SECURITY_AUDIT_REPORT.md) |
| **HO-03** | Scientific Validation Engine (`M2.1` cascade, `M2.2` PostGIS exposure, `M2.3` SCIP/CBC optimizer, `M2.4` sensitivity, `M2.5` GIS workspace & ETL) | **DONE & VERIFIED** | [`PHASE2_LINUX_VERIFICATION.md`](./PHASE2_LINUX_VERIFICATION.md), [`FINAL_SCIENTIFIC_VALIDATION_REPORT.md`](./FINAL_SCIENTIFIC_VALIDATION_REPORT.md) |
| **HO-04** | Explainable Bottleneck & Marginal Resource Advisor (`T4.1`) + Retrospective Historical Replay CLI (`T6.1` / `T4.2`) | **DONE & VERIFIED** | `app/core/counterfactuals.py`, `scripts/validate_historical.py`, `templates/historical_event_schema.json` |
| **HO-05** | Regression (`61/61` unique pytest checks + `SCIP`/`CBC` + `PostGIS`), JS syntax/static mirror parity, & performance benchmarks | **DONE & VERIFIED** | [`FINAL_TEST_AND_BENCHMARK_REPORT.md`](./FINAL_TEST_AND_BENCHMARK_REPORT.md) |
| **HO-06** | Live Browser Evaluator QA (Desktop `1440x900` + Mobile `390x844`, `M2.4` Sweep, `T4.1` Bottlenecks, CSV download) | **DONE & PASSED** | Re-verified post-fix (`0` JS console errors, `HTTP 200` on `/counterfactuals`, `/sensitivity`, `/report/csv`) |
| **HO-07** | Full APSDMA Institutional Documentation & Proposal Package (`FINAL_*.md` + Pilot Charter / Data Request) | **DONE** | `docs/apsdma/FINAL_*.md`, `AGENCY_DATA_REQUEST.md`, `APSDMA_PILOT_PROPOSAL.md` |

---

## 2. External Actions Owned by APSDMA / Participating Departments (Before Controlled Pilot Launch)

- [ ] **EXT-01 Hosting Provision:** Allocate hardened Ubuntu `22.04`/`24.04` LTS staging VM (APSDC / NIC / approved host) with Docker Engine + Compose v2 + CA-issued TLS certificates.
- [ ] **EXT-02 Secrets & Access Setup:** Generate `>= 32`-char `DIGITWIN_SECRET_KEY` and `POSTGRES_PASSWORD` in `.env` (`DIGITWIN_AUTH_MODE=strict`), bootstrap district operator/admin accounts (`DIGITWIN_BOOTSTRAP_USERS_JSON`), and provision CSP once domain FQDN is assigned.
- [ ] **EXT-03 Authorized GIS & Topology Transfer:** Supply sanitized `EPSG:4326` inventories and feeder dependencies from APTRANSCO/DISCOMs, RWS&S/CDMA, Health, DoT/BSNL, R&B, and APSAC via [`AGENCY_DATA_REQUEST.md`](./AGENCY_DATA_REQUEST.md) + `scripts/prepare_ap_gis.py`.
- [ ] **EXT-04 Retrospective Calibration Drill:** Execute `scripts/validate_historical.py` against `1–2` past Andhra Pradesh cyclone/flood outage logs with joint DEOC utility engineers (`PLT-03`).
- [ ] **EXT-05 External Security VAPT:** Complete independent CERT-In empanelled VAPT and resolve any `CRITICAL`/`HIGH` findings prior to ingesting sensitive infrastructure coordinates (`PLT-06`).
