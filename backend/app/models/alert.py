"""Operator-facing alerts raised by the rules engine."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    raised_at: Mapped[datetime] = mapped_column(DateTime, index=True)

    machine_pk: Mapped[int | None] = mapped_column(
        ForeignKey("machines.id", ondelete="CASCADE"), nullable=True, index=True
    )
    machine_id: Mapped[str] = mapped_column(String(16), index=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    severity: Mapped[str] = mapped_column(String(16), index=True)
    message: Mapped[str] = mapped_column(Text)

    metric_name: Mapped[str | None] = mapped_column(String(48), nullable=True)
    metric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    related_record_id: Mapped[str | None] = mapped_column(String(32), nullable=True)

    acknowledged: Mapped[int] = mapped_column(Integer, default=0, index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(32), nullable=True)

    machine = relationship("Machine", back_populates="alerts", lazy="noload")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Alert {self.alert_id} {self.kind} {self.severity}>"
