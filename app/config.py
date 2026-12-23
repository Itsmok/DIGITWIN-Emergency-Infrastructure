"""
DIGITWIN: Central Application Configuration
Reads runtime, database, security, and CORS configuration strictly from environment variables.
Never hardcode production secrets or credentials in source control.
"""

import os
import secrets
from typing import List


def _parse_origins(raw: str) -> List[str]:
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or ["http://localhost:8000", "http://127.0.0.1:8000"]


class Settings:
    PROJECT_NAME: str = "Digi Twin - Emergency Infrastructure"
    VERSION: str = "1.1.0-apsdma-pilot"
    API_V1_PREFIX: str = "/api/v1"

    # Database (SQLite default; PostgreSQL/PostGIS pilot URL configurable via env)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./digitwin.db")

    # Server Binding
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    # Security & RBAC ('demo' allows showcase access + optional role sign-in; 'strict' enforces JWT/Bearer RBAC)
    AUTH_MODE: str = os.getenv("DIGITWIN_AUTH_MODE", "demo").strip().lower()
    PUBLIC_DEMO_READONLY: bool = os.getenv("DIGITWIN_PUBLIC_DEMO_READONLY", "false").strip().lower() in ("1", "true", "yes")
    _ENV_SECRET = os.getenv("DIGITWIN_SECRET_KEY", "").strip()
    SECRET_KEY: str = _ENV_SECRET if _ENV_SECRET else secrets.token_urlsafe(32)
    HAS_CONFIGURED_SECRET: bool = bool(_ENV_SECRET)
    TOKEN_TTL_MINUTES: int = max(5, int(os.getenv("DIGITWIN_TOKEN_TTL_MINUTES", "480")))
    RATE_LIMIT_RPM: int = max(30, int(os.getenv("DIGITWIN_RATE_LIMIT_RPM", "240")))
    BOOTSTRAP_USERS_JSON: str = os.getenv("DIGITWIN_BOOTSTRAP_USERS_JSON", "").strip()
    REDIS_URL: str = os.getenv("REDIS_URL", "").strip()
    REQUIRE_REDIS_IN_STRICT: bool = os.getenv("DIGITWIN_REQUIRE_REDIS", "false").strip().lower() in ("1", "true", "yes")
    EXPOSE_WORKER_PID_FOR_TEST: bool = os.getenv("DIGITWIN_EXPOSE_WORKER_PID_FOR_TEST", "false").strip().lower() in ("1", "true", "yes")
    WORKERS: int = max(1, int(os.getenv("UVICORN_WORKERS", os.getenv("WEB_CONCURRENCY", "1"))))

    # CORS Origins (Explicit allowlist avoids wildcard + credentials anti-pattern)
    CORS_ORIGINS: List[str] = _parse_origins(
        os.getenv(
            "DIGITWIN_CORS_ORIGINS",
            "http://localhost:8000,http://127.0.0.1:8000,https://digitwin-emergency.netlify.app",
        )
    )

    def is_postgres(self) -> bool:
        url = os.getenv("DATABASE_URL", self.DATABASE_URL).strip().lower()
        return url.startswith("postgresql://") or url.startswith("postgres://") or url.startswith("postgresql+psycopg://")

    def validate_startup_security(self) -> None:
        """
        Fail-closed security guard executed on application startup.
        Strict institutional pilot mode refuses boot without an explicit 32+ char secret,
        safe CORS policy, or shared Redis when multi-worker or explicitly required.
        """
        if self.AUTH_MODE != "strict":
            return

        env_secret = os.getenv("DIGITWIN_SECRET_KEY", "").strip()
        if not self.HAS_CONFIGURED_SECRET or len(self.SECRET_KEY) < 32:
            if not env_secret or len(env_secret) < 32:
                raise RuntimeError(
                    "DIGITWIN_AUTH_MODE=strict requires DIGITWIN_SECRET_KEY (>= 32 characters) in environment."
                )

        if any(origin.strip() == "*" for origin in self.CORS_ORIGINS):
            raise RuntimeError("DIGITWIN_AUTH_MODE=strict forbids wildcard '*' in DIGITWIN_CORS_ORIGINS.")

        if (self.WORKERS > 1 or self.REQUIRE_REDIS_IN_STRICT) and not self.REDIS_URL:
            raise RuntimeError(
                "DIGITWIN_AUTH_MODE=strict with multiple workers or DIGITWIN_REQUIRE_REDIS=true requires REDIS_URL."
            )

        if self.REDIS_URL:
            from app.core.redis_store import SharedSecurityStore
            store = SharedSecurityStore(url=self.REDIS_URL)
            if not store.ping():
                raise RuntimeError("DIGITWIN_AUTH_MODE=strict failed Redis health check.")


settings = Settings()
