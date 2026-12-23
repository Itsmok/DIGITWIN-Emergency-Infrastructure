"""
DIGITWIN: Authentication, RBAC Session & Security Audit Router
Provides login verification, role inspection, demo-mode evaluation token helper
(strictly disabled when DIGITWIN_AUTH_MODE=strict), and backend-protected audit logs.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.config import settings
from app.core.security import (
    VALID_ROLES,
    create_access_token,
    decode_access_token,
    get_client_ip,
    hash_password,
    login_tracker,
    require_roles,
    resolve_principal,
    shared_store,
    verify_password,
)
from app.database import db_get_audit_logs, db_get_user, db_list_users, db_revoke_token, db_upsert_user, db_write_audit_log

router = APIRouter(tags=["Security & Audit"])
_logout_bearer = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(..., description="One of readonly_analyst, response_officer, district_operator, apsdma_admin, system_admin")
    full_name: str = Field(default="", max_length=120)
    district_scope: str = Field(default="all", max_length=64)


class DemoRoleTokenRequest(BaseModel):
    role: str = Field(default="district_operator")
    username: str = Field(default="demo_evaluator", min_length=2, max_length=64)


@router.get("/auth/mode")
def get_auth_mode(principal: dict = Depends(resolve_principal)):
    """Returns active authentication mode, caller role context, and available RBAC roles."""
    return {
        "auth_mode": settings.AUTH_MODE,
        "has_configured_secret": settings.HAS_CONFIGURED_SECRET,
        "token_ttl_minutes": settings.TOKEN_TTL_MINUTES,
        "supported_roles": list(VALID_ROLES),
        "current_principal": principal,
    }


@router.post("/auth/login")
def login(req: LoginRequest, request: Request):
    """Authenticates a registered user via salted PBKDF2-HMAC-SHA256 verification and returns a signed Bearer token."""
    username = req.username.strip()
    client_ip = get_client_ip(request)
    retry_after = login_tracker.check_locked(username, client_ip)
    if retry_after > 0:
        db_write_audit_log(
            actor_username=username,
            actor_role="anonymous",
            action="LOGIN_THROTTLED",
            resource_type="session",
            outcome="DENIED",
            client_ip=client_ip,
            details=f"Temporary lockout active ({retry_after}s remaining)",
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Retry in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db_get_user(username)
    if not user or not user.get("is_active") or not verify_password(req.password, user["password_hash"]):
        locked_for = login_tracker.record_failure(username, client_ip)
        db_write_audit_log(
            actor_username=username,
            actor_role="anonymous",
            action="LOGIN",
            resource_type="session",
            outcome="DENIED",
            client_ip=client_ip,
            details="Invalid username or password" + (f" (lockout {locked_for}s triggered)" if locked_for else ""),
        )
        if locked_for:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many failed login attempts. Account/IP throttled for {locked_for} seconds.",
                headers={"Retry-After": str(locked_for)},
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    login_tracker.clear(username, client_ip)
    token = create_access_token(
        username=user["username"],
        role=user["role"],
        district_scope=user.get("district_scope", "all"),
    )
    db_write_audit_log(
        actor_username=user["username"],
        actor_role=user["role"],
        action="LOGIN",
        resource_type="session",
        outcome="SUCCESS",
        client_ip=client_ip,
        details=f"Signed Bearer token issued for district_scope={user.get('district_scope', 'all')}",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in_minutes": settings.TOKEN_TTL_MINUTES,
        "username": user["username"],
        "role": user["role"],
        "district_scope": user.get("district_scope", "all"),
    }


@router.post("/auth/logout")
def logout(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_logout_bearer),
):
    """Revokes the supplied Bearer token's jti identifier until expiration."""
    if not creds or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required to log out.")
    claims = decode_access_token(creds.credentials)
    jti = claims.get("jti", "")
    exp = int(claims.get("exp", 0))
    if jti:
        db_revoke_token(jti, exp)
        if shared_store.is_enabled():
            try:
                shared_store.cache_revoked_jti(jti, exp, int(claims.get("iat", 0)))
            except Exception:
                pass
    db_write_audit_log(
        actor_username=claims["sub"],
        actor_role=claims["role"],
        action="LOGOUT",
        resource_type="session",
        resource_id=jti,
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details="Bearer token revoked cleanly",
    )
    return {"status": "revoked", "jti": jti}


@router.post("/auth/demo-token")
def issue_demo_evaluation_token(req: DemoRoleTokenRequest, request: Request):
    """
    Issues a temporary RBAC evaluation token strictly when DIGITWIN_AUTH_MODE=demo.
    Disabled with HTTP 403 in 'strict' government deployment mode.
    """
    if settings.AUTH_MODE != "demo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo evaluation tokens are disabled when DIGITWIN_AUTH_MODE=strict.",
        )
    if req.role not in VALID_ROLES:
        raise HTTPException(status_code=422, detail=f"Invalid role '{req.role}'.")
    if settings.PUBLIC_DEMO_READONLY and req.role != "readonly_analyst":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public read-only demonstration mode restricts evaluation tokens to 'readonly_analyst'.",
        )

    token = create_access_token(username=req.username, role=req.role, district_scope="all", ttl_minutes=60)
    db_write_audit_log(
        actor_username=req.username,
        actor_role=req.role,
        action="DEMO_TOKEN_ISSUE",
        resource_type="session",
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"Issued 60m demo RBAC role token ({req.role})",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": req.role,
        "username": req.username,
        "notice": "Demo evaluation token only; disabled in DIGITWIN_AUTH_MODE=strict.",
    }


@router.get("/auth/users")
def list_users(principal: dict = Depends(require_roles("system_admin", "apsdma_admin", strict_admin=True))):
    """Lists registered user metadata (never exposes password hashes). Requires Admin role."""
    return db_list_users()


@router.post("/auth/users", status_code=status.HTTP_201_CREATED)
def upsert_user(
    req: UserCreateRequest,
    request: Request,
    principal: dict = Depends(require_roles("system_admin", strict_admin=True)),
):
    """Creates or updates an operator/admin account. Restricted strictly to system_admin."""
    if req.role not in VALID_ROLES:
        raise HTTPException(status_code=422, detail=f"Role must be one of: {', '.join(VALID_ROLES)}")

    created = db_upsert_user(
        username=req.username.strip(),
        password_hash=hash_password(req.password),
        role=req.role,
        full_name=req.full_name.strip(),
        district_scope=req.district_scope.strip() or "all",
    )
    db_write_audit_log(
        actor_username=principal["username"],
        actor_role=principal["role"],
        action="ADMIN_ACTION",
        resource_type="user",
        resource_id=req.username.strip(),
        outcome="SUCCESS",
        client_ip=get_client_ip(request),
        details=f"Upserted user role={req.role} scope={req.district_scope}",
    )
    return created


@router.get("/audit/logs")
def get_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    action: Optional[str] = Query(None),
    actor: Optional[str] = Query(None),
    principal: dict = Depends(require_roles("apsdma_admin", "system_admin", strict_admin=True)),
):
    """Returns append-only operation audit logs. Restricted to APSDMA / System Administrators."""
    return db_get_audit_logs(limit=limit, action=action, actor=actor)
