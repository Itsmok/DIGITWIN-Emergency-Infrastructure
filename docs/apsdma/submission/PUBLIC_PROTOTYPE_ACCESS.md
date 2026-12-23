# DIGITWIN – Public Prototype Deployment Architecture & Access Guide

**Target Configuration Branch:** `feat/apsdma-public-demo-delivery`  
**Deployment Status Honest Disclosure:**
- **Docker Container & Cloud Blueprint (`render.yaml`, `Dockerfile`):** **COMPLETE & TESTED** (local FastAPI server in `DIGITWIN_PUBLIC_DEMO_READONLY=true` mode verified cleanly via browser acceptance QA; Ubuntu 24.04 Docker container build & OR-Tools `SCIP 10.0.0`/`Cbc 2.10.12` verified on GitHub Actions CI).
- **Live Public HTTPS URL:** **REQUIRES EXTERNAL HOSTING ACCOUNT APPROVAL / TOKEN.** No Render, Railway, Fly.io, Netlify, AWS/GCP, or VPS SSH credentials exist in this autonomous environment, and repository rules prohibit creating external accounts or purchasing hosting without your explicit authorization. *(Note: The legacy site `https://digitwin-emergency.netlify.app/` still serves an older static build from `main` without M2.1–M2.5 backend APIs or OR-Tools MIP.)*

---

## 1. Deployment Path Architecture Comparison (Phase A Audit)

| Deployment Option | Included Functionality | Trade-Offs | Recommendation |
| :--- | :--- | :--- | :---: |
| **Option A: Static Frontend Only (Netlify / GitHub Pages)** | Leaflet map, client JS heuristic & local offline fallback | **Loses** FastAPI REST endpoints (`/docs`, `/api/v1/*`), native Linux OR-Tools `SCIP`/`CBC` MIP solver, PostGIS spatial queries, server CSV/HTML exports, `/api/health/ready`, and RBAC enforcement. | **Not Recommended** as primary APSDMA showcase |
| **Option B: Single-Container Cloud PaaS (`Dockerfile` + `render.yaml`)** | Full SPA frontend + FastAPI REST API + OpenAPI `/docs` + **Linux OR-Tools `SCIP`/`CBC`** + SQLite WAL + `PUBLIC_DEMO_READONLY` security mode on **one HTTPS origin** | Free-tier PaaS containers sleep after ~15 min inactivity (cold start ~25–40s); uses SQLite WAL unless optional managed Postgres add-on is attached. | **RECOMMENDED** for instant zero-laptop APSDMA public demonstration |
| **Option C: Full 4-Service Docker Compose (`docker-compose.yml`)** | Everything in Option B + **PostgreSQL 15 / PostGIS 3.4**, **Redis 7** multi-worker state, **2 Uvicorn workers**, & **Nginx TLS 1.2/1.3** | Requires an Ubuntu Linux VM / cloud host (`2 vCPU / 4 GB RAM`) + domain & TLS certs. | **RECOMMENDED** for controlled Tier 2 District Institutional Pilot |

---

## 2. Public Read-Only Safety Architecture (`DIGITWIN_PUBLIC_DEMO_READONLY=true`)

When hosting an open public prototype URL for external reviewers, visitors must be able to run simulations and inspect optimizer outputs **without** letting anonymous internet callers alter shared database assets or mint admin tokens:
- **Enforced Backend Role:** Anonymous visitors receive `readonly_analyst` (`read`, `simulate`, `optimize`, `export`).
- **Functional Public Flows (`200 OK`):** All regional assets, flood/cyclone/grid-trip scenarios, session custom field incidents (`custom_incidents`), time-stepping (`T+0h..T+24h`), OR-Tools MIP solver, `T4.1` counterfactual bottlenecks, `M2.4` bounded sensitivity sweeps, CSV/HTML exports, and `/docs` Swagger UI.
- **Blocked Persistent Mutations (`403 Forbidden`):** `POST /api/v1/assets/{id}/fault`, `POST /api/v1/assets/{id}/repair`, `POST /api/v1/gis/import/*`, `POST /api/v1/auth/users`, and `/api/v1/auth/demo-token` escalation above `readonly_analyst`. Interactive map fault/repair buttons automatically switch to session-local state in the visitor's browser.

---

## 3. One-Step Public HTTPS Launch Instructions (No Code Edits Needed)

### Fast Path 1: Deploy Full Stack to Render.com (Free Tier Docker Blueprint)
1. Sign in to [https://dashboard.render.com](https://dashboard.render.com) with your GitHub account (`Itsmok`).
2. Click **New +** -> **Blueprint** (or **New Web Service** -> **Build and deploy from a Git repository**).
3. Select repository `Itsmok/DIGITWIN-Emergency-Infrastructure` and branch **`feat/apsdma-public-demo-delivery`**.
4. Render automatically reads [`render.yaml`](../../../render.yaml), builds `Dockerfile` with native Linux OR-Tools (`SCIP`/`CBC`), sets `DIGITWIN_PUBLIC_DEMO_READONLY=true`, generates `DIGITWIN_SECRET_KEY`, and probes `/api/health/live`.
5. Once live, open `https://<your-service>.onrender.com/` and verify `/api/health` shows `"ortools_available": true` and `"public_demo_readonly": true`.

### Fast Path 2: Local Reproducible Launch (Desktop Demonstration)
```bash
git checkout feat/apsdma-public-demo-delivery
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000/` (full dashboard) and `http://127.0.0.1:8000/docs` (OpenAPI Swagger).
