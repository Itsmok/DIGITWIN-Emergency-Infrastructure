# DIGITWIN – Autonomous Execution Baseline & Code Audit (Phase A)

**Timestamp (IST):** `2026-12-23T13:28:00+05:30`  
**Active Branch:** `feat/apsdma-phase2-scientific-validation`  
**Audited Local HEAD:** `1d8b6a31a382b5e936a76ebc7a0fb3303e841afa` (`1d8b6a3`, ahead 3 commits of `origin/feat/apsdma-phase2-scientific-validation` @ `7ec568a`)  
**Protected Branches Verified Untouched:** `main` (`e9b9836`), `apsdma-readiness` (`700e439`), `feat/apsdma-pilot-readiness` (`6ce7e84`)  
**Local Regression Baseline:** `pytest tests/test_digitwin.py -q` → **`57 passed, 1 warning in 18.00s`** (Starlette `httpx` deprecation warning only)

---

## 1. Completed & Verified Milestones (Observed at Phase A)

| Milestone | Scope | Local Status | Ubuntu CI Status | Evidence Commit / Run |
| :--- | :--- | :---: | :---: | :--- |
| **Phase 1A / 1B** | PostgreSQL/PostGIS runtime adapter (`UnifiedConnection`), Redis multi-worker lockouts/rate-limiting/revocation, strict boot fail-closed, Docker/Nginx TLS, district RBAC, append-only `audit_logs` triggers | **Passed** | **Verified** | `6ce7e84` / Run `50124532557` |
| **M2.1** | Double-buffered cascade engine, strict per-service-class `OR`/`AND` isolation (`PWR`/`WTR`/`TEL`/`ACCESS`), edge `weight` math, cycle preservation, `simulation_logs.region` fix, Python/JS parity | **Passed** | **Verified** | `3f4234b` / Run `50235465214` |
| **M2.2** | Canonical `EPSG:4326` flood polygon `ST_Intersects` & geodesic cyclone radial exposure, `ST_IsValid`, `ST_PointOnSurface`, `exposure_only` separation, Leaflet 1:1 parity | **Passed** | **Verified** | `4e028ad` / Run `50235465214` |
| **M2.3** | Closed-loop network resilience uplift (`direct + indirect`, zero double counting), discrete pool & bridge-precedence makespan, OR-Tools `SCIP`/`CBC` strict fail-closed option, JS parity | **Passed** | **Verified** | `3fbbfb3` / Run `50235465214` |
| **M2.4** | Parameter uncertainty register (`observed_or_external` / `synthetic_assumption` / `unknown`), bounded OAT + seeded uniform sweeps, recommendation robustness, `ST_PointOnSurface` irregular concave/hole/MultiPolygon Python/JS parity, Impact Analytics UI | **Passed** (`57 passed`) | **Pending Push** (`Phase B` target) | `86bd466`, `2ada73f`, `1d8b6a3` |

---

## 2. Remaining Roadmap Milestones & Eligible Scope

From `docs/apsdma/FULL_INSTITUTIONAL_READINESS_ROADMAP.md` & `docs/apsdma/PHASE2_IMPLEMENTATION_ROADMAP.md`:

| Roadmap Item | Gap Identified at Phase A | Independently Executable in Code? | External Dependency Classification |
| :--- | :--- | :---: | :--- |
| **Phase B (M2.4 Ubuntu CI)** | Commits `86bd466`, `2ada73f`, `1d8b6a3` not yet pushed/run on Ubuntu `24.04` with live `SCIP 10.0.0`, `Cbc 2.10.12`, `PostGIS 3.4.3`, Redis, Nginx | **Yes** | None (`origin` push authorized on feature branch) |
| **M2.5 / T3.2 & T3.3 (GIS-to-Twin Coupling, Agency ETL & Data Research)** | Authorized AP datasets (`gis_datasets` / `imported_features`) can be stored/queried via API, **but** cannot yet be activated into runnable twin regions/layers (`_execute_simulation` / asset workspace coupling), lacks an authorized agency ETL CLI (`scripts/prepare_ap_gis.py` for `.shp`/`.gpkg`/CSV -> validated GeoJSON), lacks official source provenance registry (`M25_DATA_ACQUISITION_AND_CALIBRATION_REPORT.md`), and CSV/HTML exports only tag static demo labels | **Yes (pipeline & research)** | Real department extracts (`APTRANSCO`, `RWS&S`, `Health`, `DoT`, `R&B`, `IMD`/`CWC`) **external / not supplied** |
| **T4.1 (Explainable Counterfactual Bottleneck & `+1 Resource` Advisor)** | Optimizer currently ranks repairs and compares 4 strategies, **but** does not compute per-asset counterfactual cascade fragility (leave-one-out impact) or marginal `+1` fleet/resource unlock advisories | **Yes** | Real DEOC fleet calibration **external** |
| **T5.2 (K8s-style Liveness/Readiness Probes & Security Hardening Check)** | `main.py` exposes `/api/health` only (no dedicated `/api/health/live` vs `/api/health/ready` readiness check failing `503` when DB/Redis unavailable), and `app/core/security.py` + dependencies need full Phase E audit (`SECURITY_AUDIT_REPORT.md`) | **Yes** | External CERT-In VAPT **institutional** |
| **T6.1 / T4.2 (Historical Outage Replay & Calibration Harness)** | No `scripts/validate_historical.py` replay CLI or benchmark JSON schema exists yet to score historical event trajectories against DIGITWIN without guessing outcomes | **Yes (harness & schema)** | Actual historical event logs (`Hudhud`/`Titli`/`Michaung`/flood logs) **external / not supplied** |
| **Phase G & Phase H (Evaluator Readiness & Final Institutional Deliverable Suite)** | UI browser smoke verification & consolidation of the 10 mandatory `FINAL_*.md` institutional documents in `docs/apsdma/` | **Yes** | Formal government pilot sanction **institutional** |

---

## 3. Audit Findings: Security, CI & Code Quality Notes Observed

1. **Dependencies (`pip list`):** `fastapi 0.162.0`, `pydantic 2.14.2`, `ortools 9.15.6755`, `networkx 3.6.1`, `SQLAlchemy 2.1.6`, `httpx 0.28.1` (`StarletteDeprecationWarning` emitted by `TestClient`, minor). Notice `pip-audit` is not installed locally; inspect whether `psycopg` & `redis` are inside Docker (`requirements.txt` includes them for Ubuntu container).
2. **Nginx TLS & Production Rate Limits:** `docker-compose.yml` isolates Postgres (`5432`), Redis (`6379`), and FastAPI (`8000`) on `digitwin_internal`, publishing only `:80` and `:443` via `nginx`. `.env` production config sets `DIGITWIN_RATE_LIMIT_RPM=120`; only `docker compose exec -T ... pytest` passes `-e DIGITWIN_RATE_LIMIT_RPM=2000`.
3. **Health Endpoints:** Adding `/api/health/live` (process liveness) and `/api/health/ready` (`503` when strict-mode Redis or DB ping fails) will satisfy `T5.2` cleanly without breaking existing `/api/health` contract.
4. **Scientific Integrity:** Zero ML models exist today (`AI-01`). All new M2.5/T4.1/T6.1 components must explicitly preserve provenance separation and reject any synthetic-as-observed conflation.

---

## 4. Recommended Autonomous Execution Order

1. **Phase B:** Commit baseline docs (`[skip ci]` not used so CI validates current HEAD + M2.4) → push `feat/apsdma-phase2-scientific-validation` → monitor `.github/workflows/phase2-linux-validation.yml` → fix any CI issues until green → update `PHASE2_LINUX_VERIFICATION.md`.
2. **Phase C (`M2.5`):** Research authoritative public AP/India disaster & infrastructure portals (`APSDMA`, `IMD`, `CWC`, `NRSC Bhuvan`, `OGD data.gov.in`, `CEA`/`APTRANSCO`, `PMGSY`/`R&B`, `NDMA`), implement GIS-to-Twin Workspace Activation + `scripts/prepare_ap_gis.py` ETL CLI + provenance export propagation, author `M25_DATA_ACQUISITION_AND_CALIBRATION_REPORT.md`.
3. **Phase D (`T4.1`, `T4.2`, `T5.2`, `T6.1`):** Implement Counterfactual Bottleneck & Marginal Resource Advisor (`/api/v1/optimizer/counterfactuals`), `/api/health/live` & `/api/health/ready`, and `scripts/validate_historical.py` historical replay CLI + synthetic benchmark template.
4. **Phase E, F & G:** Perform complete security audit (`SECURITY_AUDIT_REPORT.md`), execute UI/browser & backend regression checks, push final code commits to Ubuntu CI (`phase2-linux-validation.yml`) and verify all checks pass on Linux.
5. **Phase H:** Author all 10 `FINAL_*.md` institutional deliverables grounded exclusively in observed results, commit with clean working tree, push final documentation, and verify clean remote state.
