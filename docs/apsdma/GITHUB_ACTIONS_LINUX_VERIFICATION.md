# DIGITWIN – GitHub Actions Ubuntu Integration Verification Ledger

**Target Branch:** `feat/apsdma-pilot-readiness`  
**Workflow File:** [`.github/workflows/phase1b-linux-integration.yml`](file:///C:/Users/MOKSHAGNA/.gemini/antigravity/scratch/DIGITWIN-Emergency-Infrastructure/.github/workflows/phase1b-linux-integration.yml)  
**Supporting Live Probe:** [`scripts/verify_live_stack.py`](file:///C:/Users/MOKSHAGNA/.gemini/antigravity/scratch/DIGITWIN-Emergency-Infrastructure/scripts/verify_live_stack.py)  
**Execution Purpose:** Temporary, reproducible Linux integration verification on GitHub-hosted `ubuntu-24.04` runners as a staging alternative (never production deployment and not a substitute for government VAPT/staging approval).

---

## Current Status: PASSED ON GITHUB ACTIONS (`PHASE 1B VERIFIED`)

**Verified Workflow Run:** [`50124532557`](https://github.com/Itsmok/DIGITWIN-Emergency-Infrastructure/actions/runs/50124532557) (`conclusion=success`, job `154555245628`, artifact `phase1b-linux-integration-logs` ID `17148332822`, sha256 `c78831ac8a9e24829ce89082fb56cef607f38430cf603a50f19247eec8a7c676`)  
**Verified Code Commit SHA:** `a77e65a241bd4253fa347036a5911bd84f4370c1` (`feat/apsdma-pilot-readiness`)  
**Execution Completion Timestamp:** `2026-12-17T18:21:00Z`

*(Earlier failed diagnostic CI runs on `feat/apsdma-pilot-readiness`: `50114810649` (`59b0d39` — psycopg `%` DDL placeholder error fixed in `6e34645`), `50118874066` (`6e34645` — slim container `ps` binary missing & shell quote stripping fixed in `b1c1622`), `50120955049` (`b1c1622` — `curl -I` HTTP `HEAD` against `GET`-only `/api/health` fixed in `202f25e`), and `50122490468` (`202f25e` — container unit test assuming `redis:6379` DNS unreachability fixed in `a77e65a`).)*

---

## Recorded Execution Evidence (Run `50124532557`)

| Evidence Field | Recorded Value from Actual CI Run |
| :--- | :--- |
| **Workflow Run ID / URL** | `50124532557` — `https://github.com/Itsmok/DIGITWIN-Emergency-Infrastructure/actions/runs/50124532557` |
| **Commit SHA** | `a77e65a241bd4253fa347036a5911bd84f4370c1` (`refs/heads/feat/apsdma-pilot-readiness`) |
| **Runner OS (`uname -a`)** | `Linux runnervmdxvd2 7.0.0-1020-azure #21~24.04.2-Ubuntu SMP PREEMPT Tue Nov 10 01:36:36 UTC 2026 x86_64 x86_64 x86_64 GNU/Linux` |
| **Docker & Compose v2 Versions** | `Docker version 28.0.4, build b8034c0` / `Docker Compose version v2.38.2` |
| **PostgreSQL & PostGIS Versions** | `PostgreSQL 15.8` (`postgis/postgis:15-3.4-alpine`), `PostGIS_Lib_Version() = 3.4.3`, schema `001_postgis_schema` |
| **Redis Version** | `Redis server v=7.4.12 sha=00000000:0 malloc=jemalloc-5.3.0 bits=64 build=97c9b7ac751c8f00` |
| **OR-Tools Native CBC Solver (`CreateSolver("CBC")`)** | `OR-Tools CBC verified directly: status=OPTIMAL, obj=100.0, x=[0,1,1]`; app `/api/health` reported `ortools_available: true`, optimizer used `Google OR-Tools MIP Solver (SCIP/CBC Branch & Bound)` |
| **Distinct Uvicorn Worker PIDs Behind Nginx** | `['10', '9']` (both booted with `auth_mode=strict, ortools=True, env_users=2, postgres=True` and observed handling concurrent HTTPS requests through `nginx:1.27-alpine`) |

### Check-by-Check Classification (`PASS` / `FAIL` / `BLOCKED` / `NOT TESTED`)

| Check | Exact CI Step / Command | Exit Code | Status | Artifact Evidence |
| :--- | :--- | :---: | :---: | :--- |
| Compose Validate, Build & Hard Health Gate | Steps 5–6: `docker compose config -q`, `docker compose build --no-cache digitwin`, `docker compose up -d`, `READY=True` + `/proc` >=2 Uvicorn workers + `env_users=2` | `0` | **PASS** | `compose_ps.txt`, `uvicorn_workers.txt`, `compose_logs.txt` (all 4 containers healthy) |
| Host Port Isolation (`ss -tln`) & Internal Egress Block | Step 7: `! ss -tln \| grep -E ":(8000\|5432\|6379)\s"` + socket connect check to `1.1.1.1:443` | `0` | **PASS** | `listening_ports.txt` (only `80`, `443`, `22`, `53` listening; `8000`/`5432`/`6379` absent) |
| TLS 1.3 Handshake & Security Headers | Step 8: `openssl s_client` + `curl -kfsSD - -o /dev/null https://127.0.0.1/api/health` | `0` | **PASS** | `tls_handshake.txt` (`TLSv1.3`, `TLS_AES_256_GCM_SHA384`), `https_headers.txt` (`HTTP/2 200`, HSTS, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, no Nginx version) |
| Explicit OR-Tools CBC MIP Verification | Step 9: `pywraplp.Solver.CreateSolver("CBC")` knapsack trap (`status=OPTIMAL`, `obj=100.0`, `x=[0,1,1]`) | `0` | **PASS** | `ortools_cbc_verify.txt` |
| Live Multi-Worker Nginx HTTPS, PostGIS Point+Polygon, District `403`, Lockout, Revocation & Isolated RL | Step 10: `python3 scripts/verify_live_stack.py --phase main --rpm-limit 120` | `0` | **PASS** | `live_stack_main.txt` (`PIDs ['10', '9']`, 32 assets / 42 edges, cross-district `403`, `429` lockout & `198.51.100.77` #121 throttle, `POLYGON`/`POINT`, CSV+HTML exports) |
| PostGIS Geometries, `audit_logs` `UPDATE`/`DELETE` Blocks, TX Rollback, `002_rollback.sql` & `pg_dump`/`pg_restore` | Step 11: `psql -v ON_ERROR_STOP=1 ...`, `ST_GeometryType(geom)`, `pg_dump -Fc` / `pg_restore` parity | `0` | **PASS** | `postgis_version.txt`, `postgis_geometries.txt` (`ST_Point` + `ST_Polygon` SRID `4326`), `pg_tx_rollback.txt` (`0`), `pg_restore_parity.txt` (`Source=32,2,1,24,001_postgis_schema Restored=32,2,1,24,001_postgis_schema`) |
| Exact Redis Key Cleanup, Isolated Boot Failure, Live `503` Outage & Restartless Recovery | Step 12: `DEL digitwin:rl:198.51.100.77`, `docker compose run --no-deps ...` isolated Redis refusal, `stop redis` -> `503`, `start redis` -> `200` without restarting `digitwin` | `0` | **PASS** | `redis_version.txt`, `isolated_redis_boot_fail.txt` (`ConnectionError: Error 111`), `redis_outage.txt` (`503`), `redis_recovered.txt` (`200`) |
| Container Pytest Regression & Host JS Syntax | Step 13: `digitwin` `pytest tests/test_digitwin.py -v` + `node --check js/app.js` + `node --check static/js/app.js` | `0` | **PASS** | `pytest_in_container.txt` (`35 passed, 1 warning in 1.72s`) |
| Sanitized Log Collection & Secret Scrubbing | Step 14: remove `.env`, `ci-secrets.env`, `.dump`, `certs/`, verify zero secret patterns in artifacts | `0` | **PASS** | Zero JWTs, private keys, generated `CI_*` passwords, or `.env` files present in downloaded artifact `17148332822` |
| Public CA ACME Certificate Issuance / Live DNS & External Government VAPT | External public DNS domain, Port 80/443 internet reachability & external VAPT assessment | — | **NOT TESTED** | Staging used ephemeral self-signed SAN cert + local `/.well-known/acme-challenge/ci-probe.txt` static mount check (`HTTP 200`) |
| APSDMA Live Operational Deployment / Production Netlify Change | Explicitly prohibited by scope (`main` at `e9b9836` & `apsdma-readiness` at `700e439` untouched; zero Netlify changes) | — | **NOT TESTED** | Out of scope for Phase 1B verification |

---

## Documented Limitations Remaining Regardless of CI
- Self-signed staging certificate verifies Nginx TLS 1.2/1.3 cipher termination and ACME webroot mount mechanics (`/.well-known/acme-challenge/ci-probe.txt`), **not** live public CA Let's Encrypt issuance/renewal over an internet-routable domain.
- Ephemeral runner lifecycle resets after Compose teardown (`docker compose down -v`); long-horizon soak testing, automated external off-host backup retention drills, and independent CERT-In empanelled VAPT remain external institutional pilot prerequisites.
- All pre-seeded infrastructure (`32` assets, `42` edges across Bhimavaram/Palakollu) and hazard scenarios remain explicitly labelled **synthetic demonstration data**, pending authorized APSDMA/departmental geospatial datasets.
