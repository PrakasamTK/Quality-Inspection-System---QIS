"""Connection manager for all WebSocket channels.

One manager instance owns every socket. Broadcast is fan-out with per-socket
error isolation: a client that dies mid-send is dropped without disturbing the
rest of the room, which is the failure mode that actually happens on a shop
floor when an HMI tablet goes to sleep.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from datetime import timezone
from typing import Any

from fastapi import WebSocket

from app.core.config import settings
from app.core.logging import get_logger
from app.utils.serialization import jsonable
from app.utils.time import iso, utcnow

log = get_logger(__name__)

CHANNELS = ("inspections", "machines", "alerts")


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)
        self._sequence: dict[str, int] = defaultdict(int)
        self._sent: dict[str, int] = defaultdict(int)
        self._last_at: dict[str, str | None] = defaultdict(lambda: None)
        self._buffer: dict[str, deque] = {
            c: deque(maxlen=settings.MAX_LIVE_BUFFER) for c in CHANNELS
        }
        self._lock = asyncio.Lock()

    # -- lifecycle ---------------------------------------------------------
    async def connect(self, channel: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._rooms[channel].add(ws)
        log.info("WS connect  channel=%s  clients=%d", channel, len(self._rooms[channel]))
        await self._send(ws, {
            "channel": channel,
            "event": "connected",
            "sequence": self._sequence[channel],
            "timestamp": iso(utcnow()),
            "payload": {
                "message": f"Subscribed to '{channel}'.",
                "buffered": len(self._buffer[channel]),
            },
        })

    async def disconnect(self, channel: str, ws: WebSocket) -> None:
        async with self._lock:
            self._rooms[channel].discard(ws)
        log.info("WS disconnect  channel=%s  clients=%d", channel, len(self._rooms[channel]))

    # -- sending -----------------------------------------------------------
    async def _send(self, ws: WebSocket, frame: dict) -> bool:
        try:
            await ws.send_json(jsonable(frame))
            return True
        except Exception:
            return False

    async def broadcast(self, channel: str, event: str, payload: dict[str, Any]) -> int:
        """Fan out one frame. Returns how many clients received it."""
        self._sequence[channel] += 1
        frame = {
            "channel": channel,
            "event": event,
            "sequence": self._sequence[channel],
            "timestamp": iso(utcnow()),
            "payload": payload,
        }
        self._buffer[channel].append(frame)

        async with self._lock:
            targets = list(self._rooms[channel])

        dead: list[WebSocket] = []
        delivered = 0
        for ws in targets:
            if await self._send(ws, frame):
                delivered += 1
            else:
                dead.append(ws)

        if dead:
            async with self._lock:
                for ws in dead:
                    self._rooms[channel].discard(ws)
            log.debug("WS pruned %d dead sockets on %s", len(dead), channel)

        self._sent[channel] += delivered
        self._last_at[channel] = frame["timestamp"]
        return delivered

    async def replay(self, channel: str, ws: WebSocket, limit: int = 25) -> int:
        """Send the most recent buffered frames to a late joiner."""
        frames = list(self._buffer[channel])[-limit:]
        for f in frames:
            await self._send(ws, f)
        return len(frames)

    # -- introspection -----------------------------------------------------
    def stats(self) -> list[dict]:
        return [
            {
                "channel": c,
                "connections": len(self._rooms[c]),
                "messages_sent": self._sent[c],
                "last_message_at": self._last_at[c],
            }
            for c in CHANNELS
        ]

    def total_connections(self) -> int:
        return sum(len(v) for v in self._rooms.values())


manager = ConnectionManager()
