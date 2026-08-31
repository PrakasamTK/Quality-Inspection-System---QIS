"""Typed publish helpers — endpoints and the simulator call these, never
`manager.broadcast` directly, so event names stay in one place."""

from __future__ import annotations

from typing import Any

from app.ws.manager import manager


async def publish_inspection(payload: dict[str, Any]) -> int:
    return await manager.broadcast("inspections", "inspection.created", payload)


async def publish_machine_tick(payload: dict[str, Any]) -> int:
    return await manager.broadcast("machines", "machine.tick", payload)


async def publish_machine_status(payload: dict[str, Any]) -> int:
    return await manager.broadcast("machines", "machine.status_changed", payload)


async def publish_alert(payload: dict[str, Any]) -> int:
    return await manager.broadcast("alerts", "alert.raised", payload)


async def publish_alert_ack(payload: dict[str, Any]) -> int:
    return await manager.broadcast("alerts", "alert.acknowledged", payload)


async def publish_kpis(payload: dict[str, Any]) -> int:
    return await manager.broadcast("machines", "kpi.update", payload)
