"""WebSocket envelope schemas.

Every frame on every channel uses the same envelope so the frontend can have
one typed handler instead of three.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ChannelName = Literal["inspections", "machines", "alerts"]


class WSEnvelope(BaseModel):
    channel: ChannelName
    event: str = Field(..., description="e.g. inspection.created, machine.tick")
    sequence: int
    timestamp: str
    payload: dict[str, Any] = Field(default_factory=dict)


class WSHello(BaseModel):
    channel: ChannelName
    event: str = "connected"
    sequence: int = 0
    timestamp: str
    payload: dict[str, Any] = Field(default_factory=dict)


class WSClientCommand(BaseModel):
    action: Literal["ping", "subscribe", "unsubscribe", "replay"]
    machine_id: str | None = None
    limit: int = 25


class ChannelStats(BaseModel):
    channel: str
    connections: int
    messages_sent: int
    last_message_at: str | None
