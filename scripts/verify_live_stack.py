"""
DIGITWIN: Live Compose Stack Integration Verifier (Linux Staging / GitHub Actions)
Exercises real Nginx HTTPS -> Multi-Worker Uvicorn -> PostgreSQL/PostGIS & Redis
without mocks or test stubs. Exits non-zero immediately on any assertion failure.
"""

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.request


def _ctx(insecure: bool = True) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if insecure:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _http(url: str, method: str = "GET", headers=None, body=None, follow_redirect: bool = True):
    req = urllib.request.Request(url, method=method, headers=headers or {})
    data = json.dumps(body).encode("utf-8") if isinstance(body, (dict, list)) else body
    if isinstance(body, (dict, list)):
        req.add_header("Content-Type", "application/json")
    if not follow_redirect:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        opener = urllib.request.build_opener(NoRedirect, urllib.request.HTTPSHandler(context=_ctx()))
    else:
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_ctx()))
    try:
        with opener.open(req, data=data, timeout=15) as resp:
            return resp.status, dict(resp.headers), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers), err.read().decode("utf-8", errors="replace")


def run_pre_stop_checks(base_https: str, base_http: str, admin_user: str, admin_pass: str, op_user: str, op_pass: str, rpm_limit: int) -> None:
    print("1. Verifying HTTP -> HTTPS redirect & ACME HTTP-01 endpoint...")
    st, hdrs, _ = _http(f"{base_http}/api/health", follow_redirect=False)
    assert st == 301 and hdrs.get("Location", "").startswith("https://"), f"Expected 301 redirect, got {st} {hdrs}"

    st_acme, _, acme_body = _http(f"{base_http}/.well-known/acme-challenge/ci-probe.txt", follow_redirect=False)
    assert st_acme == 200 and "DIGITWIN-ACME-OK" in acme_body, f"ACME path check failed: {st_acme} {acme_body}"

    print("2. Verifying HTTPS /api/health, TLS headers, OR-Tools CBC, PostGIS, and Redis...")
    st, hdrs, raw = _http(f"{base_https}/api/health")
    assert st == 200, f"Health check failed: {st} {raw}"
    hdr_lower = {k.lower(): v for k, v in hdrs.items()}
    assert "strict-transport-security" in hdr_lower, "Missing HSTS header"
    assert hdr_lower.get("x-frame-options") == "DENY", f"Missing X-Frame-Options: {hdr_lower}"
    assert hdr_lower.get("x-content-type-options") == "nosniff", f"Missing nosniff: {hdr_lower}"
    assert "nginx/" not in hdr_lower.get("server", "").lower(), f"Nginx version leaked: {hdr_lower.get('server')}"

    health = json.loads(raw)
    print("Health payload:", json.dumps(health, indent=2))
    assert health["auth_mode"] == "strict", health
    assert health["ortools_available"] is True, "Expected Linux OR-Tools native CBC solver active"
    assert health["shared_rate_limit_backend"] == "redis", health
    assert health["database"]["database_backend"] == "postgresql+postgis", health
    assert health["database"]["schema_version"] == "001_postgis_schema", health
    assert health["database"]["assets_seeded"] == 32, health
    assert health["database"]["edges_seeded"] == 42, health

    print("3. Verifying anonymous strict rejection & disabled demo-token...")
    assert _http(f"{base_https}/api/v1/assets")[0] == 401
    assert _http(f"{base_https}/api/v1/auth/demo-token", method="POST", body={"role": "system_admin"})[0] == 403

    print("4. Logging in via real Postgres users & testing CRUD, GIS PostGIS import, Simulation, OR-Tools MIP, Exports...")
    st_adm, _, adm_raw = _http(f"{base_https}/api/v1/auth/login", method="POST", body={"username": admin_user, "password": admin_pass})
    assert st_adm == 200, adm_raw
    adm_tok = json.loads(adm_raw)["access_token"]
    adm_h = {"Authorization": f"Bearer {adm_tok}"}

    st_op, _, op_raw = _http(f"{base_https}/api/v1/auth/login", method="POST", body={"username": op_user, "password": op_pass})
    assert st_op == 200, op_raw
    op_tok = json.loads(op_raw)["access_token"]
    op_h = {"Authorization": f"Bearer {op_tok}"}

    # Cross-district isolation over HTTPS
    assert _http(f"{base_https}/api/v1/assets?region=bhimavaram", headers=op_h)[0] == 200
    assert _http(f"{base_https}/api/v1/assets?region=palakollu", headers=op_h)[0] == 403
    assert _http(f"{base_https}/api/v1/assets/pwr-pk-1/fault", method="POST", headers=op_h)[0] == 403
    assert _http(f"{base_https}/api/v1/export/report/csv?region=palakollu", headers=op_h)[0] == 403

    # Real CRUD fault + repair
    assert _http(f"{base_https}/api/v1/assets/pwr-4/fault", method="POST", headers=adm_h)[0] == 200
    assert _http(f"{base_https}/api/v1/assets/pwr-4/repair", method="POST", headers=adm_h)[0] == 200

    # Real GIS import -> PostGIS geometry
    st_gis, _, gis_raw = _http(
        f"{base_https}/api/v1/gis/import/geojson",
        method="POST",
        headers=adm_h,
        body={
            "dataset_name": "CI_Live_PostGIS_Test",
            "source_department": "APTRANSCO",
            "dataset_version": "1.0.0",
            "layer_type": "power_infrastructure",
            "crs": "EPSG:4326",
            "geojson": {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "id": "ci-sub-1",
                        "properties": {"name": "[CI-SYN] Pilot Sub", "sector": "PWR", "district": "West Godavari"},
                        "geometry": {"type": "Point", "coordinates": [81.51, 16.54]},
                    }
                ],
            },
        },
    )
    assert st_gis == 201, gis_raw

    # Simulation & REAL OR-Tools CBC MIP optimization
    st_sim, _, sim_raw = _http(
        f"{base_https}/api/v1/simulation/run",
        method="POST",
        headers=adm_h,
        body={"scenario_id": "cyclone", "region": "bhimavaram", "time_hour": 2, "cyclone_severity": "cat4", "surge_radius_km": 12},
    )
    assert st_sim == 200 and json.loads(sim_raw)["disrupted_count"] >= 3, sim_raw

    st_opt, _, opt_raw = _http(
        f"{base_https}/api/v1/optimizer/solve?scenario_id=cyclone&region=bhimavaram&time_hour=2",
        method="POST",
        headers=adm_h,
    )
    assert st_opt == 200, opt_raw
    opt_data = json.loads(opt_raw)
    print("Optimizer solver_engine:", opt_data["solver_engine"])
    assert "Google OR-Tools MIP Solver" in opt_data["solver_engine"], f"Expected real OR-Tools CBC solver, got: {opt_data['solver_engine']}"

    # CSV & HTML Export + Audit Logs
    st_csv, _, csv_raw = _http(f"{base_https}/api/v1/export/report/csv?region=bhimavaram&scenario_id=flood", headers=adm_h)
    assert st_csv == 200 and "DIGITWIN" in csv_raw
    st_aud, _, aud_raw = _http(f"{base_https}/api/v1/audit/logs?limit=20", headers=adm_h)
    assert st_aud == 200 and len(json.loads(aud_raw)) >= 5

    print("5. Verifying cross-worker Redis token revocation & brute-force lockout...")
    assert _http(f"{base_https}/api/v1/auth/logout", method="POST", headers=op_h)[0] == 200
    for attempt in range(4):
        assert _http(f"{base_https}/api/v1/assets?region=bhimavaram", headers=op_h)[0] == 401, f"Revoked replay succeeded on try {attempt}"

    for i in range(4):
        st_bad, _, _ = _http(f"{base_https}/api/v1/auth/login", method="POST", body={"username": op_user, "password": "WrongPassword!99"})
        assert st_bad == 401, f"Expected 401 on attempt {i+1}, got {st_bad}"
    st_lock, hdr_lock, _ = _http(f"{base_https}/api/v1/auth/login", method="POST", body={"username": op_user, "password": "WrongPassword!99"})
    assert st_lock == 429 and "retry-after" in {k.lower() for k in hdr_lock}, f"Expected 429 lockout, got {st_lock}"
    # Even valid password stays locked across workers until TTL
    assert _http(f"{base_https}/api/v1/auth/login", method="POST", body={"username": op_user, "password": op_pass})[0] == 429

    print("6. Verifying shared cross-worker Redis rate limiting...")
    hit_429 = False
    for idx in range(rpm_limit + 15):
        st_rl, _, _ = _http(f"{base_https}/api/v1/assets?region=bhimavaram", headers=adm_h)
        if st_rl == 429:
            hit_429 = True
            print(f"Shared cross-worker HTTP 429 triggered cleanly at request #{idx + 1}")
            break
        assert st_rl == 200, f"Unexpected status during rate-limit sweep: {st_rl}"
    assert hit_429, "Did not hit shared Redis rate limit across workers"
    print("PRE-STOP LIVE STACK CHECKS PASSED.")


def run_redis_outage_check(base_https: str) -> None:
    print("Verifying strict fail-closed HTTP 503 while Redis is stopped...")
    st, _, body = _http(f"{base_https}/api/v1/assets")
    assert st == 503, f"Expected fail-closed 503 when Redis unavailable in strict mode, got {st} {body}"
    print(f"Confirmed fail-closed HTTP 503 while Redis stopped: {body}")


def run_recovery_check(base_https: str, admin_user: str, admin_pass: str) -> None:
    st_h, _, raw = _http(f"{base_https}/api/health")
    assert st_h == 200 and json.loads(raw)["status"] == "healthy"
    st_l, _, lraw = _http(f"{base_https}/api/v1/auth/login", method="POST", body={"username": admin_user, "password": admin_pass})
    assert st_l == 200, f"Post-recovery login failed: {st_l} {lraw}"
    print("Post-Redis recovery HTTP 200 verified.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--phase", choices=["main", "redis-down", "redis-recovered"], required=True)
    p.add_argument("--https-url", default="https://127.0.0.1")
    p.add_argument("--http-url", default="http://127.0.0.1")
    p.add_argument("--admin-user", default="ci_admin")
    p.add_argument("--admin-pass", required=False, default="")
    p.add_argument("--op-user", default="ci_bhm")
    p.add_argument("--op-pass", required=False, default="")
    p.add_argument("--rpm-limit", type=int, default=60)
    args = p.parse_args()

    if args.phase == "main":
        run_pre_stop_checks(args.https_url, args.http_url, args.admin_user, args.admin_pass, args.op_user, args.op_pass, args.rpm_limit)
    elif args.phase == "redis-down":
        run_redis_outage_check(args.https_url)
    elif args.phase == "redis-recovered":
        run_recovery_check(args.https_url, args.admin_user, args.admin_pass)
