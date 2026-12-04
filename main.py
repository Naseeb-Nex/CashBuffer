import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.assistant import router as assistant_router
from app.api.auth import router as auth_router
from app.api.auth_local import router as auth_local_router
from app.api.analytics import router as analytics_router
from app.api.categories import router as categories_router
from app.api.review import router as review_router
from app.api.export import router as export_router
from app.api.ingestion import router as ingestion_router
from app.api.ingress import router as ingress_router
from app.api.llm import router as llm_router
from app.api.notifications import router as notifications_router
from app.api.rules import router as rules_router
from app.api.telegram import router as telegram_router
from app.api.transactions import router as transactions_router
from app.api.transactions_export import router as transactions_export_router
from app.core.config import settings, validate_settings
from app.infrastructure.persistence.db_pool import close_db_pool, get_db_pool

validate_settings(settings)  # fail fast on a bad ENCRYPTION_KEY

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cashbuffer")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize native psycopg 3 connection pool
    try:
        pool = await get_db_pool()
        if pool is not None:
            logger.info("Native psycopg 3 database connection pool initialized.")
    except Exception as e:
        logger.warning(f"Database pool initialization skipped or failed: {e}")

    # Start OAuth refresh daemon in background if available
    import asyncio

    daemon_task = None
    try:
        from app.services.oauth_daemon import oauth_refresh_daemon_loop

        daemon_task = asyncio.create_task(oauth_refresh_daemon_loop())
    except Exception as e:
        logger.debug(f"OAuth daemon not started: {e}")

    yield

    if daemon_task:
        daemon_task.cancel()
        try:
            await daemon_task
        except asyncio.CancelledError:
            pass

    await close_db_pool()
    logger.info("Database connection pool closed.")

app = FastAPI(
    title="CashBuffer API",
    description="Autonomous, multi-tenant financial assistant backend.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration (never allow "*" with credentials)
allowed_origins = [
    o.strip()
    for o in settings.ALLOWED_ORIGINS.split(",")
    if o.strip() and o.strip() != "*"
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)


@app.middleware("http")
async def add_auth_no_store_header(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/auth"):
        response.headers["Cache-Control"] = "no-store"
    return response


# Include v1 routers
api_v1_routers = [
    auth_router,
    auth_local_router,
    ingress_router,
    transactions_export_router,  # /transactions/export.csv must precede /transactions/{id}
    transactions_router,
    categories_router,
    rules_router,
    ingestion_router,
    llm_router,
    assistant_router,
    telegram_router,
    notifications_router,
    export_router,
    analytics_router,
    review_router,
]

for router in api_v1_routers:
    app.include_router(router, prefix="/api/v1")

@app.get("/health", tags=["Health"])
async def health_check():
    db_connected = False
    try:
        pool = await get_db_pool()
        db_connected = pool is not None
    except Exception:
        pass
    return {
        "status": "ok",
        "service": "cashbuffer-api",
        "database": "connected" if db_connected else "disconnected",
    }
