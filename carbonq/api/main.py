import hashlib
import json
import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from carbonq.api.middleware import ObservabilityMiddleware
from carbonq.api.rate_limit import limiter
from carbonq.api.v1.router import api_v1_router
from carbonq.core.config import get_settings
from carbonq.core.registry import registry
from carbonq.db.session import SessionLocal, init_db

settings = get_settings()
logger = logging.getLogger("carbonq.gateway")

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

WEB_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "web"
)
MAX_BODY_BYTES = 1_000_000


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Development convenience only. Production must use Alembic migrations.
    if settings.APP_ENV == "development":
        init_db()
    else:
        logger.info("Skipping init_db() in %s — use Alembic migrations.", settings.APP_ENV)
    yield


app = FastAPI(
    title="CarbonQ: Explainable Hybrid Carbon ML Framework",
    description=(
        "Auditable, Physics-Bounded Machine Learning Framework for Daily Personal Carbon Emission Estimation, "
        "Missing-Activity Reconstruction, Conformal Uncertainty Quantification, Forecasting, and What-If Analysis. "
        "Engineered for enterprise ESG technology assurance and compliance audits."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS — environment-controlled origins. Never "*" with credentials.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(ObservabilityMiddleware)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def _rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={
            "code": 429,
            "message": "Rate limit exceeded",
            "request_id": request.headers.get("X-Request-ID", ""),
        },
    )


@app.middleware("http")
async def _body_size_guard(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH"):
        request_id = request.headers.get("X-Request-ID", "")
        # A chunked body advertises no length, so this middleware cannot count
        # it. Refuse it here (an ASGI-level length check is not possible in
        # Starlette middleware) and require clients to declare a size; the
        # reverse proxy enforces the same limit for streamed bodies.
        transfer_encoding = request.headers.get("transfer-encoding", "")
        if "chunked" in transfer_encoding.lower():
            return JSONResponse(
                status_code=411,
                content={
                    "code": 411,
                    "message": "Chunked request bodies are not accepted; send Content-Length.",
                    "request_id": request_id,
                },
            )

        length = request.headers.get("content-length")
        if length is not None:
            try:
                declared = int(length)
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content={
                        "code": 400,
                        "message": "Malformed Content-Length header",
                        "request_id": request_id,
                    },
                )
            if declared < 0:
                return JSONResponse(
                    status_code=400,
                    content={
                        "code": 400,
                        "message": "Malformed Content-Length header",
                        "request_id": request_id,
                    },
                )
            if declared > MAX_BODY_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={
                        "code": 413,
                        "message": "Request body too large",
                        "request_id": request_id,
                    },
                )
    return await call_next(request)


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
        "title": "CarbonQ Executive Overview & Scientific Research API",
        "version": "1.0.0",
        "status": "operational",
        "docs": "/docs",
    }


def _check_database() -> dict:
    t0 = time.perf_counter()
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {"status": "healthy", "latency_ms": latency_ms}
    except Exception as exc:  # noqa: BLE001 — health must report, not raise
        logger.warning("Database health check failed: %s", exc)
        return {"status": "unhealthy", "latency_ms": None, "error": str(exc)}


def _check_ollama() -> dict:
    if not settings.OLLAMA_ENABLED:
        return {
            "status": "disabled",
            "detail": "OLLAMA_ENABLED=false (tests/development offline mode)",
        }
    try:
        import httpx

        with httpx.Client(timeout=2.0) as client:
            res = client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
        if res.status_code == 200:
            return {"status": "healthy", "model": settings.OLLAMA_MODEL}
        return {"status": "degraded", "detail": f"HTTP {res.status_code}"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "unreachable", "detail": str(exc)}


def _verify_registry_artifact(registry_path: str, artifact_path: str, artifact_name: str) -> dict:
    """Hash a shipped artifact against its registry entry."""
    if not os.path.exists(registry_path):
        return {"status": "unverified", "detail": "registry entry missing"}
    if not os.path.exists(artifact_path):
        return {"status": "missing_artifact", "detail": f"{artifact_name} missing"}
    try:
        with open(registry_path, "r") as f:
            reg_meta = json.load(f)
        expected = (reg_meta.get("artifacts") or {}).get(artifact_name) or reg_meta.get(
            "artifact_hash", ""
        )
        with open(artifact_path, "rb") as f:
            actual = "sha256:" + hashlib.sha256(f.read()).hexdigest()
        if not expected:
            return {"status": "unverified", "detail": "registry entry has no artifact hash"}
        if expected != actual:
            return {"status": "hash_mismatch", "expected": expected, "actual": actual}
        return {"status": "verified", "hash": actual}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


def _check_model_integrity() -> dict:
    prod_current = os.path.join("models", "production", "current.json")
    forecast = _verify_registry_artifact(
        os.path.join("models", "registry", "carbonq-forecast-cqr_v1.0.0.json"),
        os.path.join(settings.MODEL_PATH, "forecast_engine.pkl"),
        "forecast_engine.pkl",
    )
    if not os.path.exists(prod_current):
        return {"status": "unverified", "detail": "current.json missing", "forecast": forecast}
    try:
        with open(prod_current, "r") as f:
            meta = json.load(f)
        hybrid = _verify_registry_artifact(
            os.path.join("models", "registry", meta.get("registry_entry", "")),
            os.path.join(settings.MODEL_PATH, "hybrid_residual_lgb.pkl"),
            "hybrid_residual_lgb.pkl",
        )
        hybrid["forecast"] = forecast
        return hybrid
    except Exception as exc:
        return {"status": "error", "detail": str(exc), "forecast": forecast}


@app.get("/health", tags=["Health & Status"])
def health_check():
    db = _check_database()
    from carbonq.core.calculation_engine import get_models

    hybrid_eng, cqr_eng, _ = get_models()
    model_ready = hybrid_eng is not None and getattr(hybrid_eng, "model", None) is not None
    overall = "healthy" if (db["status"] == "healthy" and model_ready) else "degraded"
    return {
        "status": overall,
        "environment": settings.APP_ENV,
        "database": db,
        "model": {
            "status": "loaded" if model_ready else "fallback_mode",
            "version": settings.MODEL_VERSION,
            "integrity": _check_model_integrity(),
        },
        "factor_registry": {
            "status": "healthy",
            "factors_loaded": len(registry.factors),
            "hash": registry.registry_hash,
        },
        "ollama": _check_ollama(),
    }


@app.get("/health/live", tags=["Health & Status"])
def liveness_probe():
    """Kubernetes liveness probe: returns 200 if gateway process is running."""
    return {"status": "alive", "timestamp": time.time()}


@app.get("/health/ready", tags=["Health & Status"])
def readiness_probe():
    """Kubernetes readiness probe: verifies database, factor registry, and model availability."""
    db = _check_database()
    if db["status"] != "healthy":
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "reason": "database_unavailable",
                "detail": db.get("error"),
            },
        )
    if len(registry.factors) == 0:
        return JSONResponse(
            status_code=503, content={"status": "not_ready", "reason": "factor_registry_empty"}
        )

    from carbonq.core.calculation_engine import get_models

    hybrid_eng, cqr_eng, _ = get_models()
    model_ready = hybrid_eng is not None and getattr(hybrid_eng, "model", None) is not None
    if not model_ready and settings.APP_ENV == "production":
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "reason": "models_uncalibrated_or_missing",
            },
        )

    integrity = _check_model_integrity()
    if integrity["status"] == "hash_mismatch" and settings.APP_ENV == "production":
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "reason": "model_artifact_tampered_or_diverged",
                "detail": integrity,
            },
        )

    return {
        "status": "ready",
        "database": "connected",
        "factor_registry": f"{len(registry.factors)} factors loaded",
        "model_status": "loaded" if model_ready else "baseline_fallback",
        "model_version": settings.MODEL_VERSION,
        "model_integrity": integrity.get("status", "unknown"),
    }
