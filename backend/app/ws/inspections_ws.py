"""/ws/inspections — every scored part, as it happens."""

from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logging import get_logger
from app.ws.manager import manager

router = APIRouter()
log = get_logger(__name__)
CHANNEL = "inspections"


@router.websocket("/ws/inspections")
async def inspections_socket(ws: WebSocket) -> None:
    await manager.connect(CHANNEL, ws)
    try:
        while True:
            msg = await ws.receive_json()
            action = (msg or {}).get("action")
            if action == "ping":
                await ws.send_json({"channel": CHANNEL, "event": "pong",
                                    "sequence": 0, "timestamp": None, "payload": {}})
            elif action == "replay":
                await manager.replay(CHANNEL, ws, int(msg.get("limit", 25)))
    except WebSocketDisconnect:
        await manager.disconnect(CHANNEL, ws)
    except Exception as exc:  # pragma: no cover
        log.debug("inspections socket closed: %s", exc)
        await manager.disconnect(CHANNEL, ws)
