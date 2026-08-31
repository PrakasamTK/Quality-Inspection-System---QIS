"""Aggregates every v1 endpoint module into a single router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    alerts,
    analytics,
    batches,
    health,
    inspections,
    machines,
    model,
    predict,
    products,
    simulation,
)

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(predict.router)
api_router.include_router(inspections.router)
api_router.include_router(machines.router)
api_router.include_router(batches.router)
api_router.include_router(products.router)
api_router.include_router(alerts.router)
api_router.include_router(analytics.router)
api_router.include_router(model.router)
api_router.include_router(simulation.router)
