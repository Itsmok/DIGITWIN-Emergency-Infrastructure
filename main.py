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

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.database import init_db, db_seed_if_empty
from app.seed_data import SEED_ASSETS, SEED_EDGES, SEED_SCENARIOS
from app.core.optimizer import ORTOOLS_AVAILABLE
from app.routers import assets, simulation, optimizer, export

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("digitwin")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initializes the database schema and seeds municipal demonstration data on boot."""
    try:
        init_db()
        db_seed_if_empty(SEED_ASSETS, SEED_EDGES, SEED_SCENARIOS)
        logger.info("DIGITWIN Engine initialized: Database and demonstration assets ready.")
    except Exception as e:
        logger.warning("Database initialization warning: %s", e)
    yield

# Initialize FastAPI application
app = FastAPI(
    title="DIGITWIN: Emergency Infrastructure Decision Platform",
    description="Multi-Sector Infrastructure Digital Twin, Topological Cascade Simulator & Recovery Dispatch Solver",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS Middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(assets.router, prefix=settings.API_V1_PREFIX)
app.include_router(simulation.router, prefix=settings.API_V1_PREFIX)
app.include_router(optimizer.router, prefix=settings.API_V1_PREFIX)
app.include_router(export.router, prefix=settings.API_V1_PREFIX)

@app.get("/api/health", tags=["Health"])
def health_check():
    """System health check endpoint for monitoring and uptime probes."""
    return {
        "status": "healthy",
        "service": "DIGITWIN Emergency Infrastructure Engine",
        "version": settings.VERSION,
        "mode": "FastAPI Microservice",
        "ortools_available": ORTOOLS_AVAILABLE,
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
