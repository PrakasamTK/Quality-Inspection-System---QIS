"""Maintenance events — used to reset wear counters and explain risk spikes."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class MaintenanceEvent(Base, TimestampMixin):
    __tablename__ = "maintenance_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    machine_id: Mapped[str] = mapped_column(String(16), index=True)

    kind: Mapped[str] = mapped_column(String(32))          # TOOL_CHANGE / PM / REPAIR
    performed_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    duration_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    technician: Mapped[str | None] = mapped_column(String(32), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<MaintenanceEvent {self.event_id} {self.machine_id} {self.kind}>"
