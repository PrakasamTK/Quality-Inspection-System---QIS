"""Prediction audit log — every inference is recorded for traceability.

Quality systems are audited. Being able to answer "why was part X passed on
12 March" six months later is a hard requirement in regulated manufacturing,
so each call is appended here with its inputs hash and the model version.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PredictionAudit(Base):
    __tablename__ = "prediction_audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)

    record_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(24), index=True)   # api / batch / simulator
    machine_id: Mapped[str | None] = mapped_column(String(16), nullable=True)

    model_version: Mapped[str] = mapped_column(String(16))
    threshold_used: Mapped[float] = mapped_column(Float)
    defect_probability: Mapped[float] = mapped_column(Float)
    predicted_defect: Mapped[int] = mapped_column(Integer)

    inference_ms: Mapped[float] = mapped_column(Float, default=0.0)
    payload_digest: Mapped[str] = mapped_column(String(64), index=True)
    payload_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<PredictionAudit {self.record_id} {self.source}>"
