"""Inspection schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class InspectionOut(ORMModel):
    record_id: str
    inspected_at: datetime
    machine_id: str
    batch_id: str
    product_code: str
    operator_id: str
    shift: str
    defect_probability: float
    predicted_defect: int
    risk_band: str
    threshold_used: float
    model_version: str
    inference_ms: float
    actual_defect: int | None
    defect_type: str | None
    defect_severity: str | None
    inspection_result: str | None


class InspectionDetail(InspectionOut):
    spindle_speed_rpm: float | None = None
    feed_rate_mm_min: float | None = None
    cutting_force_n: float | None = None
    vibration_rms_mm_s: float | None = None
    tool_wear_min: float | None = None
    spindle_temp_c: float | None = None
    coolant_temp_c: float | None = None
    coolant_flow_lpm: float | None = None
    hydraulic_pressure_bar: float | None = None
    ambient_temp_c: float | None = None
    ambient_humidity_pct: float | None = None
    power_consumption_kw: float | None = None
    cycle_time_s: float | None = None
    material_hardness_hb: float | None = None
    hours_since_maintenance: float | None = None
    torque_nm: float | None = None
    is_correct: bool | None = None


class GroundTruthUpdate(BaseModel):
    """Metrology result posted back once the part has been measured."""

    actual_defect: int = Field(..., ge=0, le=1)
    defect_type: str | None = None
    defect_severity: str | None = None


class InspectionFilters(BaseModel):
    machine_id: str | None = None
    product_code: str | None = None
    shift: str | None = None
    risk_band: str | None = None
    result: str | None = None
    hours: int | None = None
