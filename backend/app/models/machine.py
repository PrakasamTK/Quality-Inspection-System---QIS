"""Machine master data + live runtime state."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Machine(Base, TimestampMixin):
    __tablename__ = "machines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    machine_id: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    machine_type: Mapped[str] = mapped_column(String(32), index=True)
    line: Mapped[str] = mapped_column(String(16), index=True)

    nominal_spindle_rpm: Mapped[float] = mapped_column(Float)
    nominal_temp_c: Mapped[float] = mapped_column(Float)

    status: Mapped[str] = mapped_column(String(16), default="RUNNING", index=True)
    machine_age_days: Mapped[float] = mapped_column(Float, default=500.0)
    hours_since_maintenance: Mapped[float] = mapped_column(Float, default=0.0)
    tool_wear_min: Mapped[float] = mapped_column(Float, default=0.0)

    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    consecutive_fails: Mapped[int] = mapped_column(Integer, default=0)

    # `noload` is deliberate. A machine accumulates tens of thousands of
    # inspections; eager-loading them would turn every machine lookup into a
    # table scan. Callers that need history query Inspection directly, filtered.
    inspections = relationship("Inspection", back_populates="machine",
                              cascade="all, delete-orphan", lazy="noload",
                               passive_deletes=True)
    alerts = relationship("Alert", back_populates="machine",
                          cascade="all, delete-orphan", lazy="noload",
                               passive_deletes=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Machine {self.machine_id} {self.machine_type} {self.status}>"
