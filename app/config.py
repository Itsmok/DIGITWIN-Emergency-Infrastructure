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
    _ENV_SECRET = os.getenv("DIGITWIN_SECRET_KEY", "").strip()
    SECRET_KEY: str = _ENV_SECRET if _ENV_SECRET else secrets.token_urlsafe(32)
    HAS_CONFIGURED_SECRET: bool = bool(_ENV_SECRET)
    TOKEN_TTL_MINUTES: int = max(5, int(os.getenv("DIGITWIN_TOKEN_TTL_MINUTES", "480")))
    RATE_LIMIT_RPM: int = max(30, int(os.getenv("DIGITWIN_RATE_LIMIT_RPM", "240")))
    BOOTSTRAP_USERS_JSON: str = os.getenv("DIGITWIN_BOOTSTRAP_USERS_JSON", "").strip()

    # CORS Origins (Explicit allowlist avoids wildcard + credentials anti-pattern)
    CORS_ORIGINS: List[str] = _parse_origins(
        os.getenv(
            "DIGITWIN_CORS_ORIGINS",
            "http://localhost:8000,http://127.0.0.1:8000,https://digitwin-emergency.netlify.app",
        )
    )


settings = Settings()
