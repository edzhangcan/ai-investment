"""
==============================================================================
FastAPI Main Application Entry Point & Server Initialization
==============================================================================
Developer Guide for Beginners:
------------------------------------------------------------------------------
1. FastAPI Framework:
   - FastAPI is a modern, high-performance web framework for building APIs with Python 3.8+.
   - We register modular routes via APIRouter objects (e.g. macro, stock, portfolio).

2. Lifespan Events (`lifespan` context manager):
   - Handles startup and shutdown logic automatically.
   - `init_db()` creates database tables if they do not exist.
   - Launches background tasks (stock universe refresh, alert scheduler, and
     market-hours pre-warmer) and cancels them gracefully on shutdown.

3. CORS Middleware:
   - Allows cross-origin requests from the React/Vite frontend (running on port 3000)
     to communicate with this FastAPI backend (running on port 8000).
==============================================================================
"""

import os
import sys
import logging
import asyncio
from contextlib import asynccontextmanager, suppress

# Step 1: Ensure project root is in Python module search path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import hmac
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from sqlmodel import Session, select, func
from backend.config import settings
from backend.database import init_db, engine
from backend.models.db_models import RecommendationSnapshotDB
from backend.routers import (
    macro, stock, debate, watchlist, alerts, portfolio,
    push_alerts, valuation_settings, news_portfolio, too_busy, pre_market, execution_ledger,
)

# Configure logging format for production and development debugging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)


def _run_universe_refresh_sync():
    """Worker function executed inside a thread pool to avoid blocking asyncio event loop."""
    try:
        from backend.engines.recommendation_engine import RecommendationEngine
        logging.info("Worker thread scanning US & Canadian stock universes for macro recommendation refresh...")
        for c in ["US", "CA"]:
            RecommendationEngine.refresh_country_all_langs(force=True, country=c, langs=("en", "zh", "hybrid"))
        logging.info("Worker thread US & CA stock universe scan complete. Next background refresh in 2 hours.")
    except Exception as e:
        logging.error(f"Error in stock universe refresh daemon thread: {e}")


async def run_universe_refresh_daemon():
    """
    Background Async Worker Daemon:
    Runs continuously every 7,200 seconds (2 hours) to calculate and cache
    recommendations for 128 North American universe stocks across English, Chinese, and Hybrid modes.
    Non-blocking: offloads heavy synchronous calculation to asyncio.to_thread.
    """
    await asyncio.sleep(10)  # Allow uvicorn to bind port and serve initial client requests

    has_snapshots = False
    try:
        with Session(engine) as session:
            count = session.exec(select(func.count(RecommendationSnapshotDB.id))).one()
            if count and count > 0:
                has_snapshots = True
                logging.info(f"Database already populated with {count} recommendation snapshots. Skipping startup scan.")
    except Exception as e:
        logging.warning(f"Failed to check initial snapshot count: {e}")

    if not has_snapshots:
        logging.info("Starting initial background Stock Universe Refresh in worker thread...")
        await asyncio.to_thread(_run_universe_refresh_sync)

    while True:
        await asyncio.sleep(7200)
        logging.info("Starting scheduled 2-Hour Stock Universe Refresh in worker thread...")
        await asyncio.to_thread(_run_universe_refresh_sync)


def _run_alert_cycle_sync():
    """Executes one alert scheduler cycle inside a worker thread so FastAPI's event loop never blocks."""
    from backend.services.alert_engine import alert_engine

    with Session(engine) as session:
        return asyncio.run(alert_engine.evaluate_scheduled_and_conditional_alerts(session))


async def run_alerts_scheduler_daemon():
    """
    Background Async Alert Scheduler Daemon:
    Runs every 120 seconds (2 minutes) to evaluate:
    1. Timezone-aware Pre-Market (09:20–09:29 ET) & EOD Kanban (15:50–15:59 ET) triggers (Mon–Fri).
    2. Conditional Watchlist & Holdings price triggers with 12-hour anti-spam cooldown protection.
    """
    await asyncio.sleep(45)  # Allow uvicorn, frontend bootstrap, and client connections to fully settle
    logging.info("Starting Automated Scheduled & Conditional Alerts Daemon (120s loop)...")
    while True:
        try:
            await asyncio.to_thread(_run_alert_cycle_sync)
        except Exception as e:
            logging.error(f"Error in scheduled alerts daemon: {e}")
        await asyncio.sleep(120)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI Lifespan Manager:
    Executes database schema creation and starts background tasks on startup,
    and cancels background tasks cleanly on shutdown.
    """
    init_db()
    logging.info("Database tables initialized successfully.")

    tasks: list[asyncio.Task] = []
    if "pytest" not in sys.modules and os.getenv("TESTING") != "true":
        tasks.append(asyncio.create_task(run_universe_refresh_daemon()))
        tasks.append(asyncio.create_task(run_alerts_scheduler_daemon()))
        if settings.ENABLE_MARKET_PREWARMER:
            from backend.services.market_prewarmer import market_prewarmer
            tasks.append(asyncio.create_task(market_prewarmer.run_forever()))

    try:
        yield
    finally:
        for t in tasks:
            t.cancel()
        for t in tasks:
            with suppress(asyncio.CancelledError):
                await t


# Create FastAPI application instance
app = FastAPI(
    title=settings.APP_NAME,
    description="Backend service powering macro scanning, fundamental review, pricing engine, multi-agent debate, and price alerts for US & CA equities.",
    version="1.0.0",
    debug=settings.DEBUG,
    lifespan=lifespan
)

# Enable GZip compression (~85-90% wire reduction on JSON payloads >= 1 KB)
app.add_middleware(GZipMiddleware, minimum_size=1000)

@app.middleware("http")
async def mobile_api_token_guard(request: Request, call_next):
    """Optional personal-access token guard when MOBILE_API_TOKEN is configured (e.g., cloud/outside-LAN deploy)."""
    token = (settings.MOBILE_API_TOKEN or "").strip()
    if (
        token
        and request.method != "OPTIONS"
        and request.url.path.startswith("/api/")
        and request.url.path != "/api/health"
    ):
        provided = (request.headers.get("x-prism-token") or "").strip()
        if not provided:
            auth = (request.headers.get("authorization") or "").strip()
            if auth.lower().startswith("bearer "):
                provided = auth[7:].strip()
        if not provided or not hmac.compare_digest(provided, token):
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing API token"})
    return await call_next(request)


# Enable CORS middleware to allow cross-origin requests from web frontend & Capacitor Android app
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register REST API Routers
app.include_router(macro.router)
app.include_router(stock.router)
app.include_router(debate.router)
app.include_router(watchlist.router)
app.include_router(alerts.router)
app.include_router(portfolio.router)
app.include_router(push_alerts.router)
app.include_router(valuation_settings.router)
app.include_router(news_portfolio.router)
app.include_router(too_busy.router)
app.include_router(pre_market.router)
app.include_router(execution_ledger.router)


@app.get("/api/health")
def health_check():
    """Simple Liveness Probe / Health Check Endpoint."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": "1.0.0",
        "env": settings.ENV
    }


@app.get("/api/health/diagnostics")
def health_diagnostics():
    """Live Resilience Telemetry: Bounded Cache hit-rates, Circuit-Breakers, Pre-Warmer & DB Pool."""
    from backend.core.resilience import get_system_diagnostics
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "diagnostics": get_system_diagnostics(),
    }


def _mount_static_mobile_pwa(application: FastAPI) -> None:
    """Serves the built Android standalone PWA from STATIC_MOBILE_DIR when present (e.g., Render Dockerfile.pwa)."""
    static_dir_env = (os.getenv("STATIC_MOBILE_DIR") or "").strip()
    if not static_dir_env:
        return
    static_root = Path(static_dir_env).resolve()
    index_html = static_root / "index.html"
    if not index_html.is_file():
        return

    assets_dir = static_root / "assets"
    if assets_dir.is_dir():
        application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="pwa_assets")
    icons_dir = static_root / "icons"
    if icons_dir.is_dir():
        application.mount("/icons", StaticFiles(directory=str(icons_dir)), name="pwa_icons")

    @application.get("/{full_path:path}", include_in_schema=False)
    def serve_mobile_pwa(full_path: str):
        if full_path.startswith("api/") or full_path in ("api", "docs", "redoc", "openapi.json"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        candidate = (static_root / full_path).resolve()
        if (
            full_path
            and str(candidate).startswith(str(static_root))
            and candidate.is_file()
        ):
            media_type = "application/manifest+json" if candidate.suffix == ".webmanifest" else None
            return FileResponse(str(candidate), media_type=media_type)
        return FileResponse(str(index_html))


_mount_static_mobile_pwa(app)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
