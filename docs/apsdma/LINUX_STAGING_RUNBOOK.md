# DIGITWIN – Reproducible Linux Staging Deployment Runbook

> **Scope & Honesty Notice:** This runbook defines the exact reproducible deployment procedure for Stage B Linux Staging (Docker Compose + FastAPI + PostgreSQL 15/PostGIS 3.4 + Redis 7 + Nginx TLS 1.2/1.3). Live Linux container execution has **not** yet run on the Windows build workstation (`docker`, `psql`, `redis-server`, and `openssl` absent; WSL denied). Every verification command below must be run and captured on the target Linux host.

---

## 1. Supported Linux Distributions & Software Prerequisites
- **Tested Target Families:** Ubuntu `22.04 LTS` / `24.04 LTS`, Debian `12 (Bookworm)`, or RHEL `9` / Rocky Linux `9`.
- **Kernel & Hardware Baseline:** x86_64 or arm64 (`>= 2` vCPU, `>= 4 GB` RAM, `>= 20 GB` persistent disk for DB/backups/containers).
- **Required Host Packages:**
  - Docker Engine **`>= 24.0`** and Docker Compose plugin **`>= v2.20`** (`docker compose version`)
  - OpenSSL `>= 3.0` (for staging cert generation or PKI CSR creation) and `curl` / `ss`
- **Ubuntu/Debian Engine Installation Example:**
  ```bash
  sudo apt-get update && sudo apt-get install -y ca-certificates curl gnupg openssl
  # Follow official Docker APT repository instructions for your OS, then install:
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
  docker --version && docker compose version
  ```

---

## 2. Clean Checkout & Environment Configuration
```bash
git clone <repo-url> DIGITWIN-Emergency-Infrastructure
cd DIGITWIN-Emergency-Infrastructure
git checkout feat/apsdma-pilot-readiness
cp .env.example .env
chmod 600 .env
```

---

## 3. Secret Generation & Handling (Never Commit `.env` or Certs)
Generate fresh cryptographically random secrets directly on the Linux staging host:
```bash
python3 - <<'PY'
import secrets
print("DIGITWIN_SECRET_KEY=" + secrets.token_urlsafe(48))
print("POSTGRES_PASSWORD=" + secrets.token_urlsafe(24))
PY
```
Update `.env` cleanly (`chmod 600 .env` remains enforced):
- `DIGITWIN_AUTH_MODE=strict`
- `DIGITWIN_SECRET_KEY=<generated 64+ char key>`
- `POSTGRES_DB=digitwin`
- `POSTGRES_USER=digitwin_app`
- `POSTGRES_PASSWORD=<generated password>`
- `DATABASE_URL=postgresql://digitwin_app:<POSTGRES_PASSWORD>@postgis:5432/digitwin`
- `REDIS_URL=redis://redis:6379/0`
- `DIGITWIN_REQUIRE_REDIS=true`
- `UVICORN_WORKERS=2`
- `DIGITWIN_CORS_ORIGINS=https://<your-staging-domain-or-localhost>`
- `NGINX_CONF_FILE=nginx-tls.conf`
- `DIGITWIN_BOOTSTRAP_USERS_JSON=[{"username":"sysadmin","password":"<MIN_12_CHAR_PASS>","role":"system_admin","district_scope":"all"}]`

---

## 4. TLS Certificate Provisioning & Renewal (`./deploy/certs/`)
Nginx expects `fullchain.pem` and `privkey.pem` inside `./deploy/certs/` (gitignored):

### Option A: Explicit Staging Self-Signed Certificate (Internal Lab Evaluation Only)
```bash
mkdir -p deploy/certs && chmod 700 deploy/certs
openssl req -x509 -nodes -newkey rsa:2048 -days 30 \
  -keyout deploy/certs/privkey.pem \
  -out deploy/certs/fullchain.pem \
  -subj "/CN=localhost/O=DIGITWIN-STAGING" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
chmod 600 deploy/certs/privkey.pem
```

### Option B: State PKI / ACME Certbot Provisioning & Renewal (Pilot Host)
1. Mount issued CA chain to `deploy/certs/fullchain.pem` and private key to `deploy/certs/privkey.pem`.
2. Ensure `./deploy/certbot/` exists (`mkdir -p deploy/certbot`); HTTP `:80` `/.well-known/acme-challenge/` serves files from `/var/www/certbot` (mounted read-only from `./deploy/certbot`) even while all other HTTP paths redirect to HTTPS `:443`.
3. Renew certificates via Certbot (`--webroot -w ./deploy/certbot`) and hot-reload Nginx without dropping DB connections:
   ```bash
   docker compose exec proxy nginx -t && docker compose exec proxy nginx -s reload
   ```

---

## 5. PostgreSQL/PostGIS & Redis Initialization
`docker-compose.yml` isolates `postgis`, `redis`, and `digitwin` inside `digitwin_internal` (`internal: true`) with **zero host ports** for `5432`, `6379`, or `8000`.

1. **Build and launch PostgreSQL/PostGIS and Redis first (automatically ordered via `depends_on`):**
   ```bash
   docker compose up -d postgis redis
   docker compose ps
   ```
2. **Verify PostGIS Schema & `schema_migrations` Initialization:**
   ```bash
   docker compose exec postgis psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT version, applied_at FROM schema_migrations;"
   docker compose exec postgis psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT PostGIS_Lib_Version();"
   ```
3. **Verify Redis Persistence & `PONG`:**
   ```bash
   docker compose exec redis redis-cli ping
   docker compose exec redis redis-cli INFO persistence | grep -E "aof_enabled|loading"
   ```

---

## 6. Migration Rollback & Repeatable Execution Check
```bash
# Test clean rollback of Migration 001 (ONLY on disposable staging pre-seed test!)
docker compose exec postgis psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /app/migrations/002_rollback.sql
# Re-apply Migration 001 cleanly and verify idempotent schema tracking
docker compose exec postgis psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /docker-entrypoint-initdb.d/001_postgis_schema.sql
```

---

## 7. Full Stack Build, Startup & Health Verification
```bash
docker compose up --build -d
docker compose ps
```
Verify **application health, OR-Tools CBC, Redis backend, Postgres backend, HSTS headers, and zero unintended port exposure**:
```bash
# Check only 80 and 443 are bound publicly
ss -tlnp | grep -E ":(80|443|8000|5432|6379)\b"

# Verify HTTPS + HSTS + Security Headers (use -k only for Option A self-signed staging cert)
curl -kfsSI https://localhost/api/health
curl -kfsS  https://localhost/api/health
# Expected JSON keys:
#   "auth_mode": "strict"
#   "ortools_available": true
#   "shared_rate_limit_backend": "redis"
#   "database": { "database_backend": "postgresql+postgis", "schema_version": "001_postgis_schema", ... }

# Run automated pytest verification inside Linux container
docker compose exec digitwin pytest tests/test_digitwin.py -v
```

---

## 8. Live PostgreSQL Backup & Restore Drill
```bash
# 1. Create consistent PostgreSQL dump into persistent backups volume
docker compose exec -T postgis pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > /tmp/digitwin_staging.dump
sha256sum /tmp/digitwin_staging.dump > /tmp/digitwin_staging.dump.sha256

# 2. Restore into a fresh verification database and compare row counts
docker compose exec -T postgis psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE IF EXISTS digitwin_restore_check; CREATE DATABASE digitwin_restore_check;"
docker compose exec -T postgis pg_restore -U "$POSTGRES_USER" -d digitwin_restore_check --no-owner < /tmp/digitwin_staging.dump
docker compose exec -T postgis psql -U "$POSTGRES_USER" -d digitwin_restore_check -c "SELECT (SELECT COUNT(*) FROM assets) AS assets, (SELECT COUNT(*) FROM audit_logs) AS audits, (SELECT COUNT(*) FROM revoked_tokens) AS revoked, (SELECT version FROM schema_migrations LIMIT 1) AS version;"
docker compose exec -T postgis psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE digitwin_restore_check;"
```

---

## 9. Graceful Shutdown & Crash Recovery Verification
```bash
# Test restart persistence across container SIGTERM/reboot
docker compose restart digitwin
docker compose ps
curl -kfsS https://localhost/api/health

# Graceful stop preserving volumes (data/postgis_data, redis_data, digitwin_backups intact)
docker compose down
# Full wipe ONLY when decommissioning ephemeral staging:
# docker compose down -v
```
