# DIGITWIN – Public Prototype Deployment Architecture & Access Guide

**Target Configuration Branch:** `feat/apsdma-public-demo-delivery`  
**Live Deployment Status:**
- **Live Public HTTPS URL:** **`https://digitwin-apsdma-demo.onrender.com`** (**LIVE** — Render Blueprint `digitwin-apsdma-demo` / `exs-dcm2e8mq1p3s73cqgu5g`, Web Service `srv-dcm2ga2fngtc73e93bs0`, Docker deploy `dep-dcm82l142hec73dk9mdg` running commit `c183493e4196f0e7477d48b2b445723640ca30f4` with `ortools-9.15.6755`, `SCIP` MIP solver, and `DIGITWIN_PUBLIC_DEMO_READONLY=true`).
- **Live OpenAPI / Swagger Docs:** `https://digitwin-apsdma-demo.onrender.com/docs`
- **Live Acceptance Evidence:** Verified across desktop (`1440x900`), mobile (`390x844`), and REST API read-only security probes in [`OVERNIGHT_FINAL_DELIVERY_REPORT.md`](./OVERNIGHT_FINAL_DELIVERY_REPORT.md) and [`LIVE_RENDER_DEPLOYMENT_ACCEPTANCE_REPORT.md`](./LIVE_RENDER_DEPLOYMENT_ACCEPTANCE_REPORT.md).
- **Hosting Plan & Storage Caveats:** Running on Render's **`Free` plan (`$0.00/mo`)** with **no Persistent Disk** (ephemeral `/app/data/digitwin.db` auto-seeds all `32` synthetic assets on boot; spins down after `15` minutes of inactivity with a `~50s+` cold-start delay; `750` free workspace hours/month cap). *(Note: Legacy `https://digitwin-emergency.netlify.app/` on `main` is deprecated in favor of this Render Blueprint URL.)*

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
