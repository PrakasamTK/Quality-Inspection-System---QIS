"""Production batches — the unit a quality engineer accepts or quarantines."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Batch(Base, TimestampMixin):
    __tablename__ = "batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    machine_id: Mapped[str] = mapped_column(String(16), index=True)
    product_code: Mapped[str] = mapped_column(String(16), index=True)
    shift: Mapped[str] = mapped_column(String(2), index=True)

    started_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    parts_inspected: Mapped[int] = mapped_column(Integer, default=0)
    parts_failed: Mapped[int] = mapped_column(Integer, default=0)
    defect_rate: Mapped[float] = mapped_column(Float, default=0.0)
    mean_risk: Mapped[float] = mapped_column(Float, default=0.0)

    status: Mapped[str] = mapped_column(String(16), default="OPEN", index=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Batch {self.batch_id} {self.parts_failed}/{self.parts_inspected}>"
