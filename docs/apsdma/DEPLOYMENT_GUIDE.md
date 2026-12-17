# DIGITWIN – Multi-Stage Deployment & Operations Guide

## Stage A: Public Demonstration Deployment (Static Edge + Optional API Origin)
- **Target:** Netlify, GitHub Pages, or static intranet hosting serving root or `static/` bundle (`index.html`, `docs.html`, `css/`, `js/`, `vendor/`).
- **Zero-Server Operation:** Frontend probes `${API_ORIGIN}/api/health`. If unreachable, it runs autonomously using client-side simulation logic (`evaluateScenarioSnapshot`, `scoreAndAllocateLocalStrategy`) and bundled local `vendor/` libraries.
- **Connecting Static Frontend to Separated Backend:** Pass `?api=https://<backend-host>` in URL, set `localStorage.digitwin_api_base`, or inject `window.DIGITWIN_CONFIG = { API_BASE_URL: "https://<backend-host>" }`. Ensure `DIGITWIN_CORS_ORIGINS` on the backend explicitly lists the frontend HTTPS origin.

---

## Stage B: Containerized Technical Pilot (Docker + OR-Tools + Optional PostGIS & Nginx)
> **Verification Notice:** Container manifests (`Dockerfile`, `docker-compose.yml`, `deploy/nginx.conf`, `.env.example`, `app/migrations/*.sql`) are audited and aligned in source control; live Docker builds and Linux OR-Tools CBC execution were not executed on this Windows host due to absent Docker daemon / WSL access (`BLOCKED BY EXTERNAL DEPENDENCY`).

### Prerequisites
1. Copy `.env.example` to `.env`:
   - Set a strong 32+ byte `DIGITWIN_SECRET_KEY`.
   - Set `DIGITWIN_AUTH_MODE=strict` for access-controlled pilot testing, or `demo` for showcase evaluation.
   - Set `DIGITWIN_BOOTSTRAP_USERS_JSON` for initial RBAC accounts (`system_admin`, `apsdma_admin`, etc.).
   - If launching PostGIS, set `POSTGRES_PASSWORD`.
2. **Launch Standard Pilot Stack (FastAPI + NetworkX + Linux OR-Tools + SQLite WAL):**
   ```bash
   docker compose up --build -d
   ```
3. **Launch Full Pilot Stack (with PostgreSQL/PostGIS & Nginx Reverse Proxy):**
   ```bash
   docker compose --profile pilot-db --profile pilot-proxy up --build -d
   ```
4. **Verify Health & Linux OR-Tools CBC Solver Activation:**
   ```bash
   curl -s http://localhost:8000/api/health
   docker compose exec digitwin python -c "from app.core.optimizer import ORTOOLS_AVAILABLE; print('ORTOOLS_AVAILABLE:', ORTOOLS_AVAILABLE)"
   ```

---

## Stage C: Government-Controlled Hosting Architecture (Trade-Offs)
DIGITWIN makes **no** assumption about pre-approved cloud providers. Three government-controlled deployment topologies are supported:

| Model | Hosting Control | Data Residency | Maintenance & Trade-offs |
| :--- | :--- | :--- | :--- |
| **AP State Data Center (APSDC) On-Premises** | Maximum physical & network custody | Strictly within state premises | Highest security isolation for official utility topology; requires local VM/K8s operations & UPS/backup maintenance. |
| **Private Government Cloud (e.g., MeghRaj / Authorized NIC)** | Dedicated VPC + VPN enclave | Domestic Indian regions only | Elastic compute scaling & managed PostGIS backups; requires formal departmental security clearance & CIDR whitelisting. |
| **Air-Gapped Command Center Appliance** | Standalone offline station / LAN | Physical command room custody | Operates offline with local `vendor/` bundles (only map basemaps need local MBTiles/GeoServer mirror if offline). |

---

## Backup, Restore & Reversible Migrations
- **Zero-Downtime Online SQLite WAL Backup & Restore:**
  ```bash
  python scripts/backup_db.py backup --out-dir ./backups
  python scripts/backup_db.py restore --file ./backups/digitwin_backup_<timestamp>.db
  ```
- **PostGIS Schema Forward & Rollback Migrations:**
  - Apply: `psql -U <user> -d <db> -f app/migrations/001_postgis_schema.sql`
  - Reverse: `psql -U <user> -d <db> -f app/migrations/002_rollback.sql`
