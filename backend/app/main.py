"""MSD Portal API — FastAPI modular monolith (M2 identity/admin + M3 attendance/notices/calendar/dashboards + M4 homework/assessments/report cards + M5 fees/payments)."""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.db import SessionLocal, init_db
from app.core.errors import install_error_handlers
from app.modules import (academics, admin, assessments, attendance, audit,
                         calendar_events, dashboard, finance, homework, identity,
                         notices, notifications, timetable)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # dev convenience; production schema via Alembic migrations
    if settings.seed_demo:  # only when MSD_SEED_DEMO=true (default false)
        from app.seed import seed_demo

        db = SessionLocal()
        try:
            seed_demo(db)
        finally:
            db.close()
    yield


app = FastAPI(title="MSD Portal API", version=settings.version,
              lifespan=lifespan)
install_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request.state.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


def _health() -> dict:
    return {"status": "ok", "service": settings.service_name,
            "version": settings.version}


app.get("/health", tags=["health"])(_health)
app.get("/v1/health", tags=["health"])(_health)

for module in (identity, admin, academics, timetable, audit,
               attendance, notifications, notices, calendar_events,
               homework, assessments, finance, dashboard):
    app.include_router(module.router, prefix="/v1")
