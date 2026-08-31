"""Liveness, readiness and runtime statistics."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSession
from app.services import health_service
from app.ws.manager import manager

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness probe")
def health() -> dict:
    return health_service.liveness()


@router.get("/health/ready", summary="Readiness probe (db + model + artifacts)")
def ready(db: DbSession) -> dict:
    return health_service.readiness(db)


@router.get("/health/stats", summary="Uptime, row counts and inference latency")
def stats(db: DbSession) -> dict:
    return health_service.stats(db)


@router.get("/health/websockets", summary="Live WebSocket channel statistics")
def websockets() -> dict:
    return {"channels": manager.stats(), "total_connections": manager.total_connections()}
