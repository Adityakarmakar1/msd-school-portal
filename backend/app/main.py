"""MSD Portal API — FastAPI modular monolith (M2 identity/admin + M3 attendance/notices/calendar/dashboards + M4 homework/assessments/report cards + M5 fees/payments + M6 hardening)."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.db import SessionLocal, init_db
from app.core.errors import install_error_handlers
from app.core.middleware import HardeningMiddleware
from app.core.observability import configure_logging
from app.modules import (academics, admin, assessments, attendance, audit,
                         calendar_events, dashboard, finance, homework, identity,
                         notices, notifications, timetable)

configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # dev convenience; production schema via Alembic migrations
    if settings.seed_demo:  # only when MSD_SEED_DEMO=true (default false;
        # config validation refuses this outright in production)
        from app.seed import seed_demo

        db = SessionLocal()
        try:
            seed_demo(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title="MSD Portal API", version=settings.version, lifespan=lifespan,
    # Interactive docs are a dev convenience; off in production.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)
install_error_handlers(app)
# CORS: explicit origin allow-list only (MSD_CORS_ORIGINS / CORS_ORIGINS);
# wildcard is dropped in config because credentials are allowed. Methods
# and headers are enumerated instead of "*" (M6 tightening).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.effective_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID", "Retry-After"],
    max_age=600,
)
# Added last = outermost: request IDs, security headers and access logs
# cover every response, including CORS preflights and error envelopes.
app.add_middleware(HardeningMiddleware)


def _health() -> dict:
    return {"status": "ok", "service": settings.service_name,
            "version": settings.version}


app.get("/health", tags=["health"])(_health)
app.get("/v1/health", tags=["health"])(_health)

for module in (identity, admin, academics, timetable, audit,
               attendance, notifications, notices, calendar_events,
               homework, assessments, finance, dashboard):
    app.include_router(module.router, prefix="/v1")
