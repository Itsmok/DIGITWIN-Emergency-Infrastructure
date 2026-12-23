# DIGITWIN – Final Institutional Deployment Guide

**Target Environment:** Ubuntu `22.04` / `24.04` LTS Linux Staging or Government Data Center VM (APSDC / NIC / Institutional Sandbox) with Docker Engine (`>= 24`) & Docker Compose v2 (`>= v2.20`).  
**Reference Operational Files:** `Dockerfile`, `docker-compose.yml`, `deploy/nginx-tls.conf`, `app/migrations/001_postgis_schema.sql`, `app/migrations/002_rollback.sql`, `scripts/backup_db.py`, `docs/apsdma/LINUX_STAGING_RUNBOOK.md`.

---

## 1. Architecture Topology

```text
Internet / APSWAN (HTTPS :443, HTTP :80 -> 301 + ACME /.well-known/)
         │
         ▼
  [ nginx:1.27-alpine (digitwin-proxy) ]   <-- digitwin_edge + digitwin_internal
         │  proxy_pass http://digitwin:8000 (X-Forwarded-For / TLS 1.2 & 1.3 + HSTS)
         ▼
  [ digitwin-platform (2+ Uvicorn Workers, non-root UID 10001, OR-Tools SCIP/CBC) ]
         │                               │
         ▼                               ▼
  [ postgis/postgis:15-3.4-alpine ]   [ redis:7-alpine ]
   (digitwin_internal only;            (digitwin_internal only;
    volume: postgis_data)               volume: redis_data)
```

- **Port Isolation:** PostGIS (`5432`), Redis (`6379`), and FastAPI (`8000`) use `expose` only on `digitwin_internal` (`internal: true`) and are unreachable from outside the host except via Nginx on ports `80`/`443`.

---

## 2. Production Secret & Environment Configuration

Create a host-only `.env` file (`chmod 600 .env`, **never commit to Git**):

```env
POSTGRES_DB=digitwin
POSTGRES_USER=digitwin_app
POSTGRES_PASSWORD=<GENERATE_STRONG_32_CHAR_RANDOM_PASSWORD>

DIGITWIN_AUTH_MODE=strict
DIGITWIN_SECRET_KEY=<GENERATE_64_CHAR_HEX_OR_BASE64_RANDOM_KEY>
DIGITWIN_REQUIRE_REDIS=true
DIGITWIN_RATE_LIMIT_RPM=120
DIGITWIN_CORS_ORIGINS=https://pilot.apsdma.example.gov.in
UVICORN_WORKERS=2
REDIS_URL=redis://redis:6379/0
DATABASE_URL=postgresql://digitwin_app:<POSTGRES_PASSWORD>@postgis:5432/digitwin
```

> **Fail-Closed Guarantee:** If `DIGITWIN_AUTH_MODE=strict` is set without a `>= 32`-char `DIGITWIN_SECRET_KEY`, with `*` in `CORS_ORIGINS`, or without reachable Redis when `UVICORN_WORKERS > 1`, application boot aborts immediately (`Settings.validate_startup_security`).

---

## 3. Deployment, Verification & Health Probes

1. **Provision TLS Certificates:** Place CA-issued `fullchain.pem` and `privkey.pem` inside `./deploy/certs/` (`chmod 600 privkey.pem`).
2. **Build & Start Stack:**
   ```bash
   docker compose up --build -d
   docker compose ps
   ```
3. **Bootstrap Admin Account & Run Readiness Check:**
   ```bash
   curl -fsS https://<HOST>/api/health/live
   curl -fsS https://<HOST>/api/health/ready
   ```
   - `/api/health/live` -> HTTP `200` `{"status":"alive",...}`.
   - `/api/health/ready` -> HTTP `200` `{"status":"ready","database_ready":true,"redis_ready":true,...}` (or fail-closed HTTP `503` if PostgreSQL or Redis disconnects).
4. **Execute Migrations Explicitly / Check Schema Version:** `001_postgis_schema.sql` mounts automatically on fresh DB initialization and can be idempotently applied via `psql -v ON_ERROR_STOP=1 -f /app/migrations/001_postgis_schema.sql` (`schema_migrations` table tracks applied revisions).

---

## 4. Backup, Restore & Agency GIS CLI Utilities

- **PostgreSQL Backup:**
  ```bash
  docker compose exec -T postgis pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > backup_$(date +%F).dump
  ```
- **Restore & Verify:**
  ```bash
  docker compose exec -T postgis pg_restore -U "$POSTGRES_USER" -d digitwin_restore --clean --if-exists < backup.dump
  ```
- **SQLite Backup (Development/Demo Mode):** `python scripts/backup_db.py backup --output ./backups/` & `python scripts/backup_db.py restore --source <file> --verify`.
- **Agency GIS Preparation (`T3.3`):** `python scripts/prepare_ap_gis.py --input raw_layer.csv --output clean.geojson --layer-type power_infrastructure --department "APTRANSCO"`
- **Historical Replay Validation (`T6.1`):** `python scripts/validate_historical.py --input event.json --output replay_metrics.json`
