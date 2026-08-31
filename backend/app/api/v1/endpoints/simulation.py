"""Control the live production simulator."""

from __future__ import annotations

from fastapi import APIRouter, Body

from app.core.config import settings
from app.schemas.common import Message
from app.simulator.runner import runner

router = APIRouter(prefix="/simulation", tags=["simulation"])


@router.get("/status", summary="Is the simulator running?")
def status() -> dict:
    return runner.status()


@router.post("/start", response_model=Message, summary="Start the live feed")
async def start() -> dict:
    await runner.start()
    return {"message": "Simulator started."}


@router.post("/stop", response_model=Message, summary="Stop the live feed")
async def stop() -> dict:
    await runner.stop()
    return {"message": "Simulator stopped."}


@router.post("/config", summary="Tune tick rate and parts per tick at runtime")
def configure(
    interval_seconds: float = Body(None, embed=True, gt=0.2, le=30),
    parts_per_tick: int = Body(None, embed=True, ge=1, le=12),
) -> dict:
    if interval_seconds is not None:
        settings.SIMULATOR_INTERVAL_SECONDS = interval_seconds
    if parts_per_tick is not None:
        settings.SIMULATOR_PARTS_PER_TICK = parts_per_tick
    return runner.status()
