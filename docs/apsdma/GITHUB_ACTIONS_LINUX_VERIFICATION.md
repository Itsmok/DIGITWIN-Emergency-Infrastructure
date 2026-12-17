# DIGITWIN – GitHub Actions Ubuntu Integration Verification Ledger

**Target Branch:** `feat/apsdma-pilot-readiness`  
**Workflow File:** `.github/workflows/phase1b-linux-integration.yml`  
**Supporting Live Probe:** `scripts/verify_live_stack.py`  
**Execution Purpose:** Temporary, reproducible Linux integration verification on GitHub-hosted `ubuntu-24.04` runners as a staging alternative (never production deployment and not a substitute for government VAPT/staging approval).

---

## Current Status: PENDING EXECUTION ON GITHUB (`NO-PUSH RESTRICTION ACTIVE`)

Because repository changes remain local (`Do not push, merge, or deploy`), the GitHub Actions workflow below has **not** executed remotely yet. Zero remote CI claims are made until the user reviews, pushes `feat/apsdma-pilot-readiness`, monitors the triggered run, and records actual run output below.

---

## How to Review & Trigger Safely on GitHub

1. **Review Security Safeguards First:**
   - Do **not** make a private repository public solely for CI minutes.
   - Keep `permissions: contents: read`, ephemeral runtime secrets masked via `::add-mask::`, zero deployment jobs, and clean artifact scrubbing (`rm -f .env ci-secrets.env *.dump deploy/certs/*`).
   - `DIGITWIN_EXPOSE_WORKER_PID_FOR_TEST=true` is enabled **only** in the ephemeral CI workflow `.env` to verify multi-worker Nginx distribution; normal default/pilot configs keep it `false` (no worker PID disclosure).
2. **Push the Feature Branch (`feat/apsdma-pilot-readiness` only) & Wait for Automatic Run:**
   ```bash
   git push -u origin feat/apsdma-pilot-readiness
   ```
   - **IMPORTANT:** Pushing `feat/apsdma-pilot-readiness` automatically triggers the `push` workflow run. **Wait for that automatically triggered run to finish—do not also manually dispatch `workflow_dispatch`**, otherwise concurrency cancellation (`cancel-in-progress: true`) will cancel the active integration run or start a duplicate job.
   - Use **Run workflow (`workflow_dispatch`)** in GitHub Actions only when re-running an already-pushed commit without making a new push.
3. Download the `phase1b-linux-integration-logs` artifact from the completed run and populate Section 2 below from actual CI outputs.

---

## Execution Evidence Template (To Populate After Actual GitHub Actions Run)

| Evidence Field | Recorded Value from Actual CI Run |
| :--- | :--- |
| **Workflow Run ID / URL** | *Pending GitHub Actions execution* |
| **Commit SHA** | *Pending (local CI remediation committed on `feat/apsdma-pilot-readiness`)* |
| **Runner OS (`uname -a`)** | *Pending (`ubuntu-24.04` configured)* |
| **Docker & Compose v2 Versions** | *Pending* |
| **PostgreSQL & PostGIS Versions** | *Pending* |
| **Redis Version** | *Pending* |
| **OR-Tools Native CBC Solver (`CreateSolver("CBC")`)** | *Pending (explicit knapsack test (`obj == 100.0`) configured)* |
| **Distinct Uvicorn Worker PIDs Behind Nginx** | *Pending (`X-Worker-PID` concurrent probe configured)* |

### Check-by-Check Ledger

| Check | Exact CI Step / Command | Exit Code | Status | Artifact Log |
| :--- | :--- | :---: | :---: | :--- |
| Compose Validate, Build & Hard Health Gate | `docker compose config -q && docker compose up -d` + `READY == True` assert | — | **PENDING** | `compose_ps.txt` |
| Host Port Isolation (`ss -tln`) & Egress Block | `! ss -tln \| grep -E ":(8000\|5432\|6379)\s"` + socket check | — | **PENDING** | `listening_ports.txt` |
| TLS Handshake & HSTS / Proxy Headers | `openssl s_client` + `curl -kfsSI https://127.0.0.1/api/health` | — | **PENDING** | `tls_handshake.txt`, `https_headers.txt` |
| Explicit OR-Tools CBC MIP Verification | `pywraplp.Solver.CreateSolver("CBC")` knapsack (`OPTIMAL`, `100.0`) | — | **PENDING** | `ortools_cbc_verify.txt` |
| Multi-Worker Nginx HTTPS, PostGIS Polygon/Point, CSV+HTML Export, District `403`, Lockout & Isolated RL | `python3 scripts/verify_live_stack.py --phase main` (`X-Worker-PID >= 2`, `198.51.100.77`) | — | **PENDING** | `live_stack_main.txt` |
| PostGIS `UPDATE`/`DELETE` Triggers, TX Rollback, `002_rollback.sql` Clean Drop & `pg_dump`/`pg_restore` | `psql -v ON_ERROR_STOP=1 ...` parity check | — | **PENDING** | `postgis_version.txt`, `postgis_geometries.txt`, `pg_tx_rollback.txt`, `pg_restore_parity.txt` |
| Exact Redis Key Cleanup, Isolated Boot Failure, Live `503` Outage & Restartless Recovery | `DEL digitwin:rl:198.51.100.77`, `docker compose run`, `stop`/`start redis` | — | **PENDING** | `isolated_redis_boot_fail.txt`, `redis_outage.txt`, `redis_recovered.txt` |
| Container Pytest & Host JS Syntax | `pytest tests/test_digitwin.py -v` + `node --check` | — | **PENDING** | `pytest_in_container.txt` |

---

## Documented Limitations Remaining Regardless of CI
- Self-signed staging certificate verifies Nginx TLS 1.2/1.3 cipher termination and ACME webroot mount mechanics (`/.well-known/acme-challenge/ci-probe.txt`), **not** public CA domain issuance/renewal.
- In Phase 1, PostGIS `imported_features.geom` stores `Point` centroids (`ST_MakePoint`) alongside full `Polygon`/`LineString` JSON in `geojson_geometry`; full `ST_GeomFromGeoJSON` polygon indexing and spatial overlap queries are scoped for Phase 3.
- Ephemeral runner lifecycle resets after teardown; multi-week soak stability and external CERT-In empanelled VAPT remain external pilot prerequisites.
