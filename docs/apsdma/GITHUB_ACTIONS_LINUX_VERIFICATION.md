# DIGITWIN – GitHub Actions Ubuntu Integration Verification Ledger

**Target Branch:** `feat/apsdma-pilot-readiness`  
**Workflow File:** `.github/workflows/phase1b-linux-integration.yml`  
**Supporting Live Probe:** `scripts/verify_live_stack.py`  
**Execution Purpose:** Temporary, reproducible Linux integration verification on GitHub-hosted `ubuntu-24.04` runners as a staging alternative (never production deployment and not a substitute for government VAPT/staging approval).

---

## Current Status: PENDING EXECUTION ON GITHUB (`NO-PUSH RESTRICTION ACTIVE`)

Because repository changes remain local (`Do not push, merge, or deploy`), the GitHub Actions workflow below has **not** executed remotely yet. Zero remote CI claims are made until the user reviews, pushes `feat/apsdma-pilot-readiness`, runs the workflow, and records the actual run output below.

---

## How to Review & Trigger Safely on GitHub

1. **Review Security Safeguards First:**
   - Do **not** make a private repository public solely for CI minutes.
   - Keep `permissions: contents: read`, ephemeral runtime secrets masked via `::add-mask::`, zero deployment jobs, and clean artifact teardown (`rm -f .env ci-secrets.env deploy/certs/* *.dump`).
2. **Push the Feature Branch (`feat/apsdma-pilot-readiness` only) & Run Manually (`workflow_dispatch`):**
   ```bash
   git push -u origin feat/apsdma-pilot-readiness
   # Then trigger in GitHub UI -> Actions -> "Phase 1B Linux Integration Verification" -> Run workflow
   # Or via GitHub CLI:
   gh workflow run phase1b-linux-integration.yml --ref feat/apsdma-pilot-readiness
   ```
3. Download the `phase1b-linux-integration-logs` artifact from the completed run and paste/summarize actual run ID, SHA, and log outputs into Section 2 below.

---

## Execution Evidence Template (To Populate After Actual GitHub Actions Run)

| Evidence Field | Recorded Value from Actual CI Run |
| :--- | :--- |
| **Workflow Run ID / URL** | *Pending GitHub Actions execution* |
| **Commit SHA** | *Pending* |
| **Runner OS (`uname -a`)** | *Pending (`ubuntu-24.04` configured)* |
| **Docker & Compose v2 Versions** | *Pending* |
| **PostgreSQL & PostGIS Versions** | *Pending* |
| **Redis Version** | *Pending* |
| **OR-Tools CBC Native Activation** | *Pending (`ORTOOLS_AVAILABLE=True` assertion configured)* |

### Check-by-Check Ledger

| Check | Exact CI Step / Command | Exit Code | Status | Artifact Log |
| :--- | :--- | :---: | :---: | :--- |
| Compose Validate & Build | `docker compose config -q && docker compose build --no-cache digitwin` | — | **PENDING** | `compose_ps.txt` |
| Host Port Isolation (`ss -tln`) | `! ss -tln \| grep -E ":(8000\|5432\|6379)\s"` | — | **PENDING** | `listening_ports.txt` |
| Egress Block (`digitwin_internal`) | `socket.connect_ex(('1.1.1.1', 443)) != 0` | — | **PENDING** | CI stdout |
| TLS Handshake & HSTS Headers | `openssl s_client` + `curl -kfsSI https://127.0.0.1/api/health` | — | **PENDING** | `tls_handshake.txt`, `https_headers.txt` |
| Multi-Worker API, PostGIS, Redis & CBC | `python3 scripts/verify_live_stack.py --phase main` | — | **PENDING** | `live_stack_main.txt` |
| Rollback, Trigger & `pg_dump`/`pg_restore` | `psql 002_rollback.sql` + `pg_dump`/`pg_restore` parity | — | **PENDING** | `postgis_version.txt`, `pg_restore_parity.txt` |
| Redis Outage `503` & Restart Recovery | `docker compose stop redis` -> `verify_live_stack.py` -> `start redis` | — | **PENDING** | `redis_outage.txt`, `redis_recovered.txt` |
| Container Pytest & JS Syntax | `pytest tests/test_digitwin.py -v` + `node --check` | — | **PENDING** | `pytest_in_container.txt` |

---

## Documented Limitations of GitHub-Hosted CI Environment
- Self-signed staging certificate verifies Nginx TLS 1.2/1.3 cipher termination and ACME challenge mount mechanics (`/.well-known/acme-challenge/ci-probe.txt`), **not** public CA domain issuance/renewal.
- Ephemeral runner lifecycle resets after teardown; multi-week endurance soak testing and CERT-In empanelled VAPT remain external pilot prerequisites.
