# DIGITWIN — Phase E Security & Production-Readiness Audit Report

**Audit Date:** 2026-12-23  
**Branch:** `feat/apsdma-phase2-scientific-validation`  
**Scope:** End-to-end static code audit + automated security/isolation test verification + Ubuntu 24.04 live Docker/PostGIS/Redis/Nginx HTTPS stack verification (`GITHUB_ACTIONS` run `51281539311` + local regression suite).

> **EVIDENCE BOUNDARY:** Every control classified as **VERIFIED** below is supported by direct source inspection in this repository AND automated or live-stack test execution. Any external governance, hardware HSM/KMS, or third-party VAPT activity outside this codebase is explicitly marked **EXTERNAL DEPENDENCY — NOT EXECUTED IN REPO**.

---

## 1. Executive Audit Summary

| Control Domain | Verdict | Key Verification Evidence |
| :--- | :---: | :--- |
| **Strict Authentication & Fail-Closed Boot** | **VERIFIED** | `app/config.py` (`Settings.validate_startup_security`), `main.py` (`lifespan`), `test_strict_startup_secret_fail_closed`, `test_strict_mode_all_api_endpoints_enforced` |
| **Password Hashing & Token Lifecycle** | **VERIFIED** | PBKDF2-HMAC-SHA256 (`120,000` iterations, `16`-byte random salt, constant-time `hmac.compare_digest`), HS256 signed tokens with `exp` & `jti`, PostgreSQL/SQLite + Redis `jti` revocation (`logout`), `test_login_bruteforce_lockout_and_token_revocation` |
| **5-Role RBAC & Audit Logging** | **VERIFIED** | `VALID_ROLES` (`readonly_analyst`, `response_officer`, `district_operator`, `apsdma_admin`, `system_admin`), server-side `require_roles(..., strict_admin=True)`, PostgreSQL trigger append-only audit enforcement (`test_audit_log_append_only_triggers`) |
| **District-Level Jurisdiction Isolation** | **VERIFIED** | Server-side `enforce_scope_access` + `enforce_asset_ids_scope` across `/assets`, `/simulation`, `/simulation/sensitivity`, `/optimizer/solve`, `/optimizer/compare`, `/optimizer/counterfactuals`, `/gis/*`, `/export/*` (`test_district_scope_isolation_all_endpoints`) |
| **Redis Shared Multi-Worker Throttling** | **VERIFIED** | Shared rate limit (`120 RPM` verified under Nginx -> 2 Uvicorn workers in Ubuntu CI run `51281539311`), login brute-force lockouts, fail-closed `503` when Redis unavailable in `strict` mode |
| **CORS, Security Headers & Error Hygiene** | **VERIFIED** | Explicit `CORS_ORIGINS` allowlist (`allow_credentials=False`, wildcard `*` rejected in strict mode), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/auth` & `/audit`, sanitized global 500 handler & `/api/health/ready` |
| **Nginx TLS 1.2/1.3 & Network Isolation** | **VERIFIED (Staging)** | `deploy/nginx-tls.conf` (`TLSv1.2 TLSv1.3`, HSTS `max-age=31536000`), `docker-compose.yml` (`digitwin_internal: internal: true`, `expose` only for PostGIS/Redis/FastAPI, non-root `USER digitwin` UID `10001`). Live HTTPS handshake verified in CI run `51281539311` |
| **GIS Ingestion & Export Sanitization** | **VERIFIED** | `MAX_GIS_FEATURES = 5000`, `MAX_CSV_BYTES = 2_000_000`, strict WGS84 bounds + GeoJSON topology validation, pure JSON/CSV parsers (no XML/XXE attack surface), `_safe_csv_cell` formula injection guard, `html.escape` in HTML executive export |
| **Browser Content-Security-Policy (CSP) Header** | **GAP DOCUMENTED** | `SecurityHeadersMiddleware` & `deploy/nginx-tls.conf` do not yet emit a `Content-Security-Policy` header because Leaflet/Tailwind runtime script compatibility with CDN/inline hooks has not been locked down with SRI hashes yet |
| **External CERT-In VAPT & Gov IdP / Vault** | **EXTERNAL DEPENDENCY** | Requires formal CERT-In empanelled VAPT audit, district NIC/APSWAN firewall policy, external secrets vault (KMS/HashiCorp Vault), and CA-issued TLS certificates before State production launch |

---

## 2. Detailed Code & Endpoint Audit Findings

### 2.1 Vulnerabilities Identified & Remediated During Phase E
1. **LOW (Remediated) — Raw Exception Strings on Unauthenticated `/api/health/ready`:**  
   - **Finding:** `main.py` previously appended `f"database_unavailable: {exc}"` and `f"redis_unavailable: {exc}"` inside unauthenticated `GET /api/health/ready` HTTP `503` responses, which could inadvertently reveal internal hostnames or driver messages during dependency outages.  
   - **Remediation:** Replaced `{exc}` with `{type(exc).__name__}` in `main.py` (`/api/health/ready`) so external orchestration probes receive deterministic `503` readiness booleans without stack or connection-string disclosure.
2. **LOW (Remediated) — Optional `dataset_id` Provenance Scope Check on Report Exports:**  
   - **Finding:** `GET /api/v1/export/report/csv` accepted `dataset_id` to stamp GIS provenance metadata without checking whether that `dataset_id` belonged to caller's authorized `district_scope`, and `/report/html` lacked the `dataset_id` provenance tag.  
   - **Remediation:** Added shared server-side jurisdiction verification on `dataset_id` provenance metadata and propagated escaped `dataset_id` provenance display into both CSV and HTML executive exports (`app/routers/export.py`).
3. **INFO (Fixed Test Contract) — Public Health Probe Exemptions in Strict API Audit Test:**  
   - **Finding:** `test_strict_mode_all_api_endpoints_enforced` previously exempted only `/api/health`, `/api/v1/auth/login`, and `/api/v1/auth/demo-token`, failing on the newly added `/api/health/live` and `/api/health/ready` Kubernetes/load-balancer probes (`T5.2`).  
   - **Remediation:** Updated `tests/test_digitwin.py` to recognize `/api/health/live` and `/api/health/ready` as intended unauthenticated infrastructure probes while asserting strict HTTP `401` on all operational `/api/v1/*` routes (including `/api/v1/gis/datasets/{dataset_id}/simulate` and `/api/v1/optimizer/counterfactuals`).

### 2.2 OWASP / Government Readiness Verification Checklist
- **SQL Injection (A03:2021):** Audited `app/database.py` across SQLite (`?`) and PostgreSQL (`%s` via `_sql`) code paths. All dynamic filter queries and inserts use parameterized bindings; dynamic column updates in `db_update_asset` use an explicit column allowlist (`allowed_fields`).
- **Broken Access Control (A01:2021):**
  - Every `/api/v1/*` endpoint rejects unauthenticated requests with `HTTP 401` in `DIGITWIN_AUTH_MODE=strict`.
  - `/api/v1/auth/demo-token` returns `HTTP 403` in `strict` mode.
  - `/api/v1/auth/users` and `/api/v1/audit/logs` enforce `require_roles(..., strict_admin=True)`.
  - District-scoped tokens receive `HTTP 403` on out-of-scope `/assets`, `/simulation`, `/simulation/step`, `/simulation/reset`, `/simulation/sensitivity`, `/optimizer/solve`, `/optimizer/compare`, `/optimizer/counterfactuals`, `/gis/*`, and `/export/*` calls (`test_district_scope_isolation_all_endpoints`).
- **Cryptographic Failures & Secret Hygiene (A02:2021):**
  - Passwords hashed with `PBKDF2-HMAC-SHA256` (`120,000` iterations + random `16`-byte salt).
  - `DIGITWIN_AUTH_MODE=strict` fails closed on startup unless `DIGITWIN_SECRET_KEY` is >=32 characters, CORS contains no `*`, and Redis is reachable when `WORKERS > 1` or `REQUIRE_REDIS_IN_STRICT=true`.
  - Zero hardcoded production secrets or `.env` files committed in repository.
- **Injection & Export Safety:**
  - CSV reports pass all string fields through `_safe_csv_cell` (`=`, `+`, `-`, `@`, `\t`, `\r` prefix neutralization).
  - HTML executive reports escape all dynamic fields with `html.escape`.
  - GIS ingestion accepts strictly validated GeoJSON/CSV (`5,000` features / `2 MB` CSV limit; no XML/GML/KML parser -> immune to XXE).
- **Container & Infrastructure Hardening:**
  - `Dockerfile` runs application under non-root `digitwin` user (`uid 10001`).
  - `docker-compose.yml` places `postgis`, `redis`, and `digitwin` on `digitwin_internal` (`internal: true`) with no host port publishing for PostGIS (`5432`), Redis (`6379`), or FastAPI (`8000`); only `proxy` (`nginx:1.27-alpine`) listens on ports `80`/`443`.
  - `nginx-tls.conf` configures `server_tokens off`, `client_max_body_size 5m`, `TLSv1.2 TLSv1.3`, HSTS, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and HTTP->HTTPS redirect preserving `/.well-known/acme-challenge/`.

---

## 3. Remaining External Security Actions Prior to State Production
1. **Strict Content-Security-Policy (CSP):** Implement non-inline event bindings and vendored script SRI/CSP headers once pilot reverse-proxy domain names are finalized.
2. **External VAPT & Key Management:** Conduct formal CERT-In empanelled Vulnerability Assessment & Penetration Testing (VAPT) on APSDMA/APSWAN staging infrastructure, bind Let's Encrypt or Government CA certificates, and inject `DIGITWIN_SECRET_KEY` / `POSTGRES_PASSWORD` from a managed vault or systemd secret store.
3. **SSO / e-Pragati / Parichay Integration (Optional):** Wire organizational OIDC/SAML gateway in front of RBAC claims if mandated by APSDMA IT policy.
