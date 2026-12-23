"""
DIGITWIN: Emergency Infrastructure Decision Support Platform
FastAPI Application Entrypoint

Serves:
- REST API v1 endpoints (/api/v1/assets, /api/v1/simulation, /api/v1/optimizer, /api/v1/export)
- Interactive Swagger UI (/docs) and Redoc (/redoc)
- Production Web Dashboard at root (/)
"""

import os
import sys
import logging
from contextlib import asynccontextmanager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from app.config import settings
from app.database import init_db, db_seed_if_empty, db_bootstrap_env_users, db_get_health_diagnostics
from app.seed_data import SEED_ASSETS, SEED_EDGES, SEED_SCENARIOS
from app.core.optimizer import ORTOOLS_AVAILABLE
from app.core.security import SecurityHeadersMiddleware, RateLimitMiddleware, hash_password, shared_store
from app.routers import assets, simulation, optimizer, export, auth, gis

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("digitwin")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Validates strict startup security and initializes database, Redis, seeds, and RBAC accounts on boot."""
    settings.validate_startup_security()
    if settings.REDIS_URL:
        try:
            shared_store.url = settings.REDIS_URL
            shared_store.connect()
        except Exception as exc:
            if settings.AUTH_MODE == "strict":
                raise RuntimeError(f"Redis connection failed in strict mode: {exc}") from exc
            logger.warning("Redis unavailable in demo mode (%s); falling back to process-local rate limit.", exc)
    init_db()
    db_seed_if_empty(SEED_ASSETS, SEED_EDGES, SEED_SCENARIOS)
    bootstrapped = db_bootstrap_env_users(hash_password)
    if not settings.HAS_CONFIGURED_SECRET:
        logger.warning("DIGITWIN_SECRET_KEY not set in environment; generated ephemeral runtime signing secret.")
    logger.info(
        "DIGITWIN Engine initialized (auth_mode=%s, ortools=%s, env_users=%d, postgres=%s).",
        settings.AUTH_MODE,
        ORTOOLS_AVAILABLE,
        bootstrapped,
        settings.is_postgres(),
    )
    yield

# Initialize FastAPI application
app = FastAPI(
    title="DIGITWIN: Emergency Infrastructure Decision Platform",
    description="Multi-Sector Infrastructure Digital Twin, Topological Cascade Simulator & Recovery Dispatch Solver",
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Defensive security & CORS middlewares
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests_per_minute=settings.RATE_LIMIT_RPM)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Prevents unhandled internal exceptions from leaking stack traces to external API callers."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal platform error. Incident logged for operator diagnostics."},
    )


# Mount API Routers
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(assets.router, prefix=settings.API_V1_PREFIX)
app.include_router(simulation.router, prefix=settings.API_V1_PREFIX)
app.include_router(optimizer.router, prefix=settings.API_V1_PREFIX)
app.include_router(export.router, prefix=settings.API_V1_PREFIX)
app.include_router(gis.router, prefix=settings.API_V1_PREFIX)

@app.get("/api/health", tags=["Health"])
def health_check():
    """System health check endpoint for monitoring, uptime probes, and pilot telemetry."""
    db_diag = {}
    try:
        db_diag = db_get_health_diagnostics()
    except Exception as exc:
        logger.warning("Health diagnostic query failed: %s", exc)
        db_diag = {"database_backend": "sqlite3", "status": "degraded"}

    return {
        "status": "healthy",
        "service": "DIGITWIN Emergency Infrastructure Engine",
        "version": settings.VERSION,
        "mode": "FastAPI Microservice",
        "auth_mode": settings.AUTH_MODE,
        "public_demo_readonly": settings.PUBLIC_DEMO_READONLY,
        "ortools_available": ORTOOLS_AVAILABLE,
        "shared_rate_limit_backend": "redis" if shared_store.is_enabled() else "in_memory",
        "database": db_diag,
    }


@app.get("/api/health/live", tags=["Health"])
def health_liveness():
    """Lightweight liveness probe (process alive and serving HTTP)."""
    return {"status": "alive", "version": settings.VERSION}


@app.get("/api/health/ready", tags=["Health"])
def health_readiness():
    """
    Fail-closed readiness probe verifying database connectivity and shared Redis health
    when strict mode or Redis coordination is configured (Roadmap T5.2).
    """
    reasons = []
    db_ok = False
    db_diag: dict = {}
    try:
        db_diag = db_get_health_diagnostics()
        db_ok = True
    except Exception as exc:
        reasons.append(f"database_unavailable:{type(exc).__name__}")

    redis_required = settings.AUTH_MODE == "strict" and (settings.WORKERS > 1 or settings.REQUIRE_REDIS_IN_STRICT)
    redis_ok = True
    if redis_required or shared_store.is_enabled():
        try:
            redis_ok = bool(shared_store.ping())
            if not redis_ok:
                reasons.append("redis_ping_failed")
        except Exception as exc:
            redis_ok = False
            reasons.append(f"redis_unavailable:{type(exc).__name__}")

    if not db_ok or (redis_required and not redis_ok):
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "database_ready": db_ok,
                "redis_ready": redis_ok,
                "reasons": reasons,
            },
        )

    return {
        "status": "ready",
        "database_ready": True,
        "redis_ready": redis_ok,
        "database": db_diag,
    }

# Static file serving: Check if static/ exists, otherwise serve root
current_dir = os.path.dirname(os.path.abspath(__file__))
static_dir = os.path.join(current_dir, "static") if os.path.exists(os.path.join(current_dir, "static")) else current_dir

# Mount static asset folders
if os.path.exists(os.path.join(current_dir, "css")):
    app.mount("/css", StaticFiles(directory=os.path.join(current_dir, "css")), name="css")
if os.path.exists(os.path.join(current_dir, "js")):
    app.mount("/js", StaticFiles(directory=os.path.join(current_dir, "js")), name="js")
if os.path.exists(os.path.join(current_dir, "vendor")):
    app.mount("/vendor", StaticFiles(directory=os.path.join(current_dir, "vendor")), name="vendor")
if os.path.exists(os.path.join(current_dir, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(current_dir, "assets")), name="assets")

@app.get("/", include_in_schema=False)
def serve_dashboard():
    """Serves the main Digi Twin command center dashboard."""
    index_path = os.path.join(current_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "DIGITWIN API online. index.html not found in root."}

@app.get("/docs.html", include_in_schema=False)
def serve_static_docs():
    """Serves the static architectural documentation page."""
    docs_path = os.path.join(static_dir, "docs.html")
    if os.path.exists(docs_path):
        return FileResponse(docs_path)
    return FileResponse(os.path.join(current_dir, "index.html"))

if __name__ == "__main__":
    import uvicorn
    host = settings.HOST
    port = settings.PORT
    print(f"Starting DIGITWIN Decision Platform on http://{host}:{port}")
    uvicorn.run("main:app", host=host, port=port, reload=True)
