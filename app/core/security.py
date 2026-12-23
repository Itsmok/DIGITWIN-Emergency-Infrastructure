"""
DIGITWIN: Cybersecurity, Authentication, RBAC & Audit Utilities
Implements:
- PBKDF2-HMAC-SHA256 salted password hashing (stdlib only, immune to native DLL blocks)
- HMAC-SHA256 signed stateless Bearer tokens with expiration & role claims
- 5-role Government RBAC hierarchy enforcement
- HTTP Security Headers & sliding-window rate-limiting middleware
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from collections import defaultdict, deque
from typing import Callable, Dict, Iterable, Optional, Set, Tuple

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from app.config import settings
from app.core.redis_store import SharedSecurityStore
from app.database import db_is_token_revoked, db_write_audit_log

logger = logging.getLogger("digitwin.security")
shared_store = SharedSecurityStore(url=settings.REDIS_URL)

# Role definitions ordered logically from lowest to highest administrative privilege
VALID_ROLES = (
    "readonly_analyst",
    "response_officer",
    "district_operator",
    "apsdma_admin",
    "system_admin",
)

ROLE_PERMISSIONS: Dict[str, Tuple[str, ...]] = {
    "readonly_analyst": ("read", "simulate", "optimize", "export"),
    "response_officer": ("read", "simulate", "optimize", "export", "mutate_ops"),
    "district_operator": ("read", "simulate", "optimize", "export", "mutate_ops", "incident_report"),
    "apsdma_admin": ("read", "simulate", "optimize", "export", "mutate_ops", "incident_report", "gis_import", "audit_read"),
    "system_admin": ("read", "simulate", "optimize", "export", "mutate_ops", "incident_report", "gis_import", "audit_read", "user_admin"),
}

_bearer_scheme = HTTPBearer(auto_error=False)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def hash_password(password: str, iterations: int = 120_000) -> str:
    """Hashes a plaintext password with a cryptographic random 16-byte salt using PBKDF2-HMAC-SHA256."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64url_encode(salt)}${_b64url_encode(dk)}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifies a plaintext password against a stored PBKDF2-HMAC-SHA256 digest in constant time."""
    try:
        scheme, iter_str, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = _b64url_decode(salt_b64)
        expected_dk = _b64url_decode(dk_b64)
        candidate_dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(candidate_dk, expected_dk)
    except Exception:
        return False


def create_access_token(
    username: str,
    role: str,
    district_scope: str = "all",
    ttl_minutes: Optional[int] = None,
) -> str:
    """Creates an HMAC-SHA256 signed stateless access token."""
    if role not in VALID_ROLES:
        raise ValueError(f"Unsupported role '{role}'")
    now = int(time.time())
    ttl_sec = (ttl_minutes or settings.TOKEN_TTL_MINUTES) * 60
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "DIGITWIN-TOKEN"}, separators=(",", ":")).encode("utf-8"))
    payload_obj = {
        "sub": username,
        "role": role,
        "district": district_scope,
        "iat": now,
        "exp": now + ttl_sec,
        "jti": secrets.token_hex(8),
    }
    payload = _b64url_encode(json.dumps(payload_obj, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Dict[str, str]:
    """Validates token structure, HMAC signature, expiration, and role claim."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token format")
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise ValueError("Invalid token signature")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        if payload.get("role") not in VALID_ROLES:
            raise ValueError("Invalid role claim")
        if shared_store.is_enabled():
            try:
                if shared_store.is_jti_cached_revoked(payload.get("jti", "")):
                    raise ValueError("Token has been revoked")
            except ValueError:
                raise
            except Exception as exc:
                if settings.AUTH_MODE == "strict":
                    raise ValueError("Shared security store unavailable") from exc
        if db_is_token_revoked(payload.get("jti", "")):
            raise ValueError("Token has been revoked")
        return payload
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


def resolve_principal(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> Dict[str, str]:
    """
    Resolves the caller identity.
    - If a Bearer token is supplied, it is ALWAYS cryptographically verified (even in demo mode).
    - If no Bearer token is supplied:
      - In 'strict' mode -> 401 Unauthorized.
      - In 'demo' mode -> assigns an anonymous demo-showcase identity scoped cleanly below admin.
    """
    if creds is not None and creds.credentials:
        claims = decode_access_token(creds.credentials)
        return {
            "username": claims["sub"],
            "role": claims["role"],
            "district_scope": claims.get("district", "all"),
            "authenticated": "true",
        }

    if settings.AUTH_MODE == "strict":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required in strict RBAC mode.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if settings.PUBLIC_DEMO_READONLY:
        return {
            "username": "public_demo_viewer",
            "role": "readonly_analyst",
            "district_scope": "all",
            "authenticated": "false",
        }

    return {
        "username": "demo_showcase_operator",
        "role": "district_operator",
        "district_scope": "all",
        "authenticated": "false",
    }


def require_roles(*allowed_roles: str, strict_admin: bool = False) -> Callable:
    """FastAPI dependency enforcing backend RBAC authorization rules."""
    allowed_set = set(allowed_roles)

    def _checker(
        request: Request,
        principal: Dict[str, str] = Depends(resolve_principal),
    ) -> Dict[str, str]:
        role = principal.get("role", "")
        # Sensitive admin/audit endpoints reject unauthenticated callers even in demo mode unless strict_admin=False
        if strict_admin and settings.AUTH_MODE == "strict" and principal.get("authenticated") != "true":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authenticated administrator token required.",
            )
        if role not in allowed_set:
            try:
                db_write_audit_log(
                    actor_username=principal.get("username", "anonymous"),
                    actor_role=role or "anonymous",
                    action="RBAC_DENIED",
                    resource_type="endpoint",
                    resource_id=request.url.path,
                    outcome="DENIED",
                    client_ip=get_client_ip(request),
                    details=f"Requires one of: {', '.join(sorted(allowed_set))}",
                )
            except Exception:
                pass
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{role}' lacks permission for this operation (requires one of: {', '.join(sorted(allowed_set))}).",
            )
        return principal

    return _checker


def normalize_scope_token(val: Optional[str]) -> str:
    """Normalizes region or district strings for strict server-side jurisdiction comparison."""
    return re.sub(r"[^a-z0-9]+", "_", (val or "").strip().lower()).strip("_")


def parse_allowed_scopes(district_scope: Optional[str]) -> Optional[Set[str]]:
    """
    Returns None when principal holds unrestricted statewide access ('all'),
    otherwise returns the exact set of normalized allowed jurisdiction tokens.
    """
    raw = (district_scope or "all").strip()
    if not raw:
        return set()
    tokens = {normalize_scope_token(part) for part in raw.split(",") if normalize_scope_token(part)}
    if not tokens or "all" in tokens or "state" in tokens or "*" in raw:
        if raw.lower() in ("all", "*", "state") or "all" in tokens:
            return None
    return tokens


def is_scope_permitted(
    principal: Dict[str, str],
    target_region: Optional[str] = None,
    target_district: Optional[str] = None,
) -> bool:
    """Checks whether caller's district_scope authorizes access to target region/district."""
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if allowed is None:
        return True
    if not allowed:
        return False

    reg_norm = normalize_scope_token(target_region)
    dist_norm = normalize_scope_token(target_district)

    if reg_norm in ("all", "state"):
        return False
    if dist_norm in ("all", "state"):
        return False

    if reg_norm and dist_norm:
        return reg_norm in allowed or dist_norm in allowed
    if reg_norm:
        return reg_norm in allowed
    if dist_norm:
        return dist_norm in allowed
    return False


def enforce_scope_access(
    principal: Dict[str, str],
    target_region: Optional[str] = None,
    target_district: Optional[str] = None,
    request: Optional[Request] = None,
    resource_id: str = "",
) -> None:
    """Enforces district/region authorization server-side and audit-logs every violation."""
    if is_scope_permitted(principal, target_region=target_region, target_district=target_district):
        return
    scope = principal.get("district_scope", "")
    req_target = target_district or target_region or "unspecified"
    try:
        db_write_audit_log(
            actor_username=principal.get("username", "anonymous"),
            actor_role=principal.get("role", "anonymous"),
            action="RBAC_DENIED",
            resource_type="jurisdiction_scope",
            resource_id=str(resource_id or req_target)[:128],
            outcome="DENIED",
            client_ip=get_client_ip(request),
            details=f"District scope '{scope}' denied access to jurisdiction '{req_target}'",
        )
    except Exception:
        pass
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Access denied: account jurisdiction scope '{scope}' cannot access '{req_target}'.",
    )


def enforce_asset_ids_scope(
    principal: Dict[str, str],
    asset_ids: Iterable[str],
    asset_region_map: Dict[str, str],
    request: Optional[Request] = None,
) -> None:
    """Rejects requests referencing assets outside the caller's authorized district_scope."""
    allowed = parse_allowed_scopes(principal.get("district_scope", "all"))
    if allowed is None:
        return
    for aid in asset_ids:
        reg = asset_region_map.get(aid)
        if reg is not None:
            enforce_scope_access(principal, target_region=reg, request=request, resource_id=aid)


class LoginAttemptTracker:
    """Sliding-window brute-force throttle backed by Redis when configured, else process memory."""

    def __init__(self, max_failures: int = 5, window_seconds: int = 300, lockout_seconds: int = 60, store: Optional[SharedSecurityStore] = None):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.lockout_seconds = lockout_seconds
        self._store = store
        self._failures: Dict[str, deque] = defaultdict(deque)
        self._locked_until: Dict[str, float] = {}

    def _active_store(self) -> SharedSecurityStore:
        return self._store if self._store is not None else shared_store

    def _key(self, username: str, client_ip: str) -> str:
        return f"{username.lower()}|{client_ip}"

    def check_locked(self, username: str, client_ip: str) -> int:
        key = self._key(username, client_ip)
        store = self._active_store()
        if store.is_enabled():
            try:
                rem = store.check_login_locked(key)
                return rem or 0
            except Exception as exc:
                if settings.AUTH_MODE == "strict":
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Distributed authentication lock store unavailable.",
                    ) from exc
        now = time.monotonic()
        until = self._locked_until.get(key, 0.0)
        if until > now:
            return max(1, int(until - now))
        self._locked_until.pop(key, None)
        return 0

    def record_failure(self, username: str, client_ip: str) -> int:
        key = self._key(username, client_ip)
        store = self._active_store()
        if store.is_enabled():
            try:
                rem = store.record_login_failure(
                    key,
                    max_failures=self.max_failures,
                    window_seconds=self.window_seconds,
                    lockout_seconds=self.lockout_seconds,
                )
                return rem or 0
            except Exception as exc:
                if settings.AUTH_MODE == "strict":
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Distributed authentication lock store unavailable.",
                    ) from exc
        now = time.monotonic()
        dq = self._failures[key]
        while dq and (now - dq[0]) > self.window_seconds:
            dq.popleft()
        dq.append(now)
        if len(dq) >= self.max_failures:
            self._locked_until[key] = now + self.lockout_seconds
            return self.lockout_seconds
        return 0

    def clear(self, username: str, client_ip: str) -> None:
        key = self._key(username, client_ip)
        store = self._active_store()
        if store.is_enabled():
            try:
                store.clear_login_failures(key)
            except Exception:
                pass
        self._failures.pop(key, None)
        self._locked_until.pop(key, None)


login_tracker = LoginAttemptTracker()


def get_client_ip(request: Optional[Request]) -> str:
    if not request:
        return "unknown"
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host if request.client else "unknown"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Applies defensive HTTP security headers cleanly on all API and web responses."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        response.headers["X-XSS-Protection"] = "0"
        if request.url.path.startswith("/api/v1/auth") or request.url.path.startswith("/api/v1/audit"):
            response.headers["Cache-Control"] = "no-store"
        if settings.EXPOSE_WORKER_PID_FOR_TEST:
            response.headers["X-Worker-PID"] = str(os.getpid())
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP sliding/shared rate limiter backed by Redis when enabled, else process memory."""

    def __init__(self, app, max_requests_per_minute: int = 240, store: Optional[SharedSecurityStore] = None):
        super().__init__(app)
        self.max_rpm = max_requests_per_minute
        self._store = store
        self._hits: Dict[str, deque] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if not path.startswith("/api/v1"):
            return await call_next(request)

        client_key = get_client_ip(request)
        active_store = self._store if self._store is not None else shared_store
        if active_store.is_enabled():
            try:
                retry_after = active_store.check_rate_limit(client_key, self.max_rpm, window_seconds=60)
                if retry_after:
                    return JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content={"detail": "Shared rate limit exceeded. Retry after cooldown window."},
                        headers={"Retry-After": str(retry_after)},
                    )
                return await call_next(request)
            except Exception:
                if settings.AUTH_MODE == "strict":
                    return JSONResponse(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        content={"detail": "Distributed rate limiter backend unavailable."},
                    )

        now = time.monotonic()
        bucket = self._hits[client_key]
        while bucket and (now - bucket[0]) > 60.0:
            bucket.popleft()

        if len(bucket) >= self.max_rpm:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Retry after cooldown window."},
                headers={"Retry-After": "60"},
            )

        bucket.append(now)
        return await call_next(request)
