# DIGITWIN – Cybersecurity Assessment & Protection Report

> **Important Disclosure:** This document records an internal engineering security review and implemented controls. DIGITWIN has **not** yet undergone independent third-party penetration testing, CERT-In empanelled VAPT auditing, or formal government security certification.

---

## 1. Threat Model & Protected Assets
- **Deployment Scope:** Public static showcase (`Stage A`), containerized APSDMA evaluation pilot (`Stage B`), and government-hosted restricted enclave (`Stage C`).
- **Assets Requiring Protection:** Infrastructure topology & location datasets (once replaced by authorized department data), operator accounts, session tokens, audit trail integrity, and scenario simulation availability.
- **Primary Threat Vectors:** Unauthorized fault/repair mutations, forged/tampered access tokens, unauthenticated access to admin/GIS-import/audit APIs, XSS in dynamic UI/HTML exports, CSV spreadsheet formula injection, unconstrained request flooding, and stack-trace leakage.

---

## 2. Findings, Severity & Fixes Applied

| ID | Finding (Pre-Audit Baseline) | Severity | Remediation Implemented | Status |
| :--- | :--- | :--- | :--- | :--- |
| **SEC-01** | Absent authentication & authorization on fault/repair and admin routes | **High** | Implemented `PBKDF2-HMAC-SHA256` password hashing (`120k` iterations, 16-byte salt), HMAC-SHA256 signed Bearer tokens, and 5-role backend RBAC (`readonly_analyst`, `response_officer`, `district_operator`, `apsdma_admin`, `system_admin`) in `app/core/security.py` & `app/routers/auth.py` | **Implemented & Tested** |
| **SEC-02** | Permissive CORS (`allow_origins=["*"]` with `allow_credentials=True`) | **Medium** | Replaced with explicit allowlist via `DIGITWIN_CORS_ORIGINS`, `allow_credentials=False`, minimal methods/headers (`main.py`) | **Implemented & Tested** |
| **SEC-03** | No security response headers or cache controls on sensitive routes | **Medium** | Added `SecurityHeadersMiddleware`: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/auth` & `/audit` | **Implemented & Tested** |
| **SEC-04** | No audit logging for logins, fault injections, imports, exports, or RBAC denials | **Medium** | Added persistent `audit_logs` table recording both successes and `RBAC_DENIED` / `LOGIN` / `LOGIN_THROTTLED` denials, queried via admin-restricted `GET /api/v1/audit/logs` | **Implemented & Tested** |
| **SEC-05** | Missing API rate limiting & per-account login brute-force throttling | **High** | Added sliding-window per-IP `RateLimitMiddleware` (`DIGITWIN_RATE_LIMIT_RPM`) plus `LoginAttemptTracker` (5 failed logins/300s locks username+IP for 60s with HTTP `429` + `Retry-After`) | **Implemented & Tested** |
| **SEC-06** | Potential CSV formula injection & HTML report XSS vectors | **Medium** | Implemented `_safe_csv_cell()` formula prefix neutralization and `html.escape()` in `export.py` + `escapeHtml()` across JS popups, inspector, and modals | **Implemented & Tested** |
| **SEC-07** | Hardcoded/predictable dev secrets risk | **High** | Enforced runtime env var loading (`DIGITWIN_SECRET_KEY`, `DIGITWIN_BOOTSTRAP_USERS_JSON`), generating random 256-bit ephemeral secret when unset; zero hardcoded passwords in Git | **Implemented & Verified** |
| **SEC-08** | No token revocation capability before expiry (`480 min` TTL) | **Medium** | Added persistent `revoked_tokens` (`jti`) denylist checked on every decode + `POST /api/v1/auth/logout` revocation endpoint | **Implemented & Tested** |
| **SEC-09** | Unhandled errors potentially exposing internals | **Low** | Added global `Exception` handler in `main.py` returning sanitized 500 JSON while logging full traceback server-side | **Implemented** |

---

## 3. Dual Operating Modes (`demo` vs `strict`)
- **Public Demonstration Mode (`DIGITWIN_AUTH_MODE=demo`, default):** Allows zero-friction UI showcase access as `demo_showcase_operator` (`district_operator`), while **always** cryptographically verifying any supplied `Authorization: Bearer` header (`401` if forged/expired/revoked) and enforcing RBAC blocks (`403` when `readonly_analyst` attempts mutations or audit reads). Temporary demo tokens (`POST /api/v1/auth/demo-token`) can test all 5 roles interactively.
- **Strict Government Pilot Mode (`DIGITWIN_AUTH_MODE=strict`):** Denies all unauthenticated API access with `401`, disables `/api/v1/auth/demo-token` with `403`, and restricts `/auth/users` and `/audit/logs` exclusively to signed administrator sessions.

---

## 4. Remaining Risks & Pre-Production Requirements
1. **No TLS Termination Inside Python App:** Production Stage B/C deployments must terminate HTTPS/TLS 1.3 at Nginx / government reverse proxy and set HSTS.
2. **In-Memory Rate & Lockout Stores:** `RateLimitMiddleware` and `LoginAttemptTracker` operate per worker process memory; multi-container horizontal scaling requires shared Redis stores.
3. **Ephemeral Signing Key in Unconfigured Dev Starts:** If `DIGITWIN_SECRET_KEY` is omitted from `.env`, restarts regenerate an ephemeral key (expected invalidation of old tokens, must set persistent 32+ byte secret in Stage B/C).
4. **Recommended Independent Assessment:** Before ingesting confidential official infrastructure coordinates, APSDMA should commission an independent CERT-In empanelled VAPT audit covering API fuzzing, infrastructure hardening, and database encryption at rest.
