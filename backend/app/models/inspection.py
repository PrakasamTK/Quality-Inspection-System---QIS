"""A single inspected part: its process snapshot, the model verdict and the
ground truth once metrology comes back."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Inspection(Base, TimestampMixin):
    __tablename__ = "inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    record_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    inspected_at: Mapped[datetime] = mapped_column(DateTime, index=True)

    machine_pk: Mapped[int | None] = mapped_column(
        ForeignKey("machines.id", ondelete="CASCADE"), nullable=True, index=True
    )
    machine_id: Mapped[str] = mapped_column(String(16), index=True)
    batch_id: Mapped[str] = mapped_column(String(32), index=True)
    product_code: Mapped[str] = mapped_column(String(16), index=True)
    operator_id: Mapped[str] = mapped_column(String(16))
    shift: Mapped[str] = mapped_column(String(2), index=True)

    # --- process snapshot (the model's inputs) ---
    #
    # Every sensor column is nullable on purpose. A plant that does not measure
    # coolant flow must store NULL, not 0.0 — zero flow means "starved", which
    # is one of the strongest defect signals in the model. Writing 0 for
    # "unknown" would silently inject a false alarm into every row.
    spindle_speed_rpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    feed_rate_mm_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    cutting_force_n: Mapped[float | None] = mapped_column(Float, nullable=True)
    vibration_rms_mm_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    tool_wear_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    spindle_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    coolant_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    coolant_flow_lpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    hydraulic_pressure_bar: Mapped[float | None] = mapped_column(Float, nullable=True)
    ambient_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    ambient_humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    power_consumption_kw: Mapped[float | None] = mapped_column(Float, nullable=True)
    cycle_time_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    material_hardness_hb: Mapped[float | None] = mapped_column(Float, nullable=True)
    hours_since_maintenance: Mapped[float | None] = mapped_column(Float, nullable=True)

    # --- model verdict ---
    defect_probability: Mapped[float] = mapped_column(Float, index=True)
    predicted_defect: Mapped[int] = mapped_column(Integer, index=True)
    risk_band: Mapped[str] = mapped_column(String(16), index=True)
    threshold_used: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(16))
    inference_ms: Mapped[float] = mapped_column(Float, default=0.0)

    # --- ground truth (arrives later, from metrology) ---
    actual_defect: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    defect_type: Mapped[str | None] = mapped_column(String(24), nullable=True, index=True)
    defect_severity: Mapped[str | None] = mapped_column(String(16), nullable=True)
    inspection_result: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)

    torque_nm: Mapped[float | None] = mapped_column(Float, nullable=True)

    machine = relationship("Machine", back_populates="inspections", lazy="selectin")

    @property
    def is_correct(self) -> bool | None:
        if self.actual_defect is None:
            return None
        return self.predicted_defect == self.actual_defect

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Inspection {self.record_id} p={self.defect_probability:.3f}>"
