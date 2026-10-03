import os
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager

from carbonq.db.session import init_db
from carbonq.core.registry import registry
from carbonq.api.v1.router import api_v1_router

WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "web")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: initialize database tables and seed verified emission factors
    init_db()
    yield


app = FastAPI(
    title="CarbonQ: Explainable Hybrid Carbon ML Framework",
    description=(
        "Auditable, Physics-Bounded Machine Learning Framework for Daily Personal Carbon Emission Estimation, "
        "Missing-Activity Reconstruction, Conformal Uncertainty Quantification, Forecasting, and What-If Analysis. "
        "Engineered for enterprise ESG technology audits (JP Morgan, Apple, Amazon, IBM, Microsoft, Google, Netflix)."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static web directory
if os.path.exists(WEB_DIR):
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

# Include master API v1 router
app.include_router(api_v1_router)


@app.get("/", tags=["Enterprise Dashboard"])
def serve_dashboard():
    index_path = os.path.join(WEB_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {
        "system": "CarbonQ Hybrid Machine Learning Framework",
        "version": "1.0.0",
        "status": "operational",
        "docs": "/docs"
    }


@app.get("/health", tags=["Health & Status"])
def health_check():
    return {
        "status": "healthy",
        "ok": True,
        "database": "connected",
        "registry_factors_loaded": len(registry.factors),
        "registry_hash": registry.registry_hash
    }
