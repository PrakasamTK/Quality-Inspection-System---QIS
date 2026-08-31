"""Machine schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class MachineOut(ORMModel):
    machine_id: str
    machine_type: str
    line: str
    status: str
    nominal_spindle_rpm: float
    nominal_temp_c: float
    machine_age_days: float
    hours_since_maintenance: float
    tool_wear_min: float
    consecutive_fails: int
    last_seen_at: datetime | None


class MachineHealth(BaseModel):
    machine_id: str
    machine_type: str
    line: str
    status: str
    health_score: float = Field(..., ge=0, le=100, description="0 = critical, 100 = nominal")
    tool_wear_pct: float
    maintenance_due_in_hours: float
    inspected_24h: int
    defects_24h: int
    defect_rate_24h: float
    mean_risk_24h: float
    open_alerts: int
    recommendation: str


class MachineStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(RUNNING|IDLE|MAINTENANCE|FAULT)$")


class MachineTrendPoint(BaseModel):
    bucket: str
    inspected: int
    defects: int
    defect_rate: float
    mean_risk: float


class MachineCreate(BaseModel):
    """Register a machine. Only identity and its two setpoints are required —
    everything else the model needs is measured per part, not per asset."""

    machine_id: str = Field(..., min_length=1, max_length=16,
                            description="Your asset tag, e.g. CNC-07 or 'Press 3'")
    machine_type: str = Field(..., min_length=1, max_length=32,
                              description="CNC_MILL, INJECTION_MOLDER, PRESS, …")
    line: str = Field("UNASSIGNED", max_length=16)
    nominal_spindle_rpm: float = Field(..., ge=0, le=100000,
                                       description="Setpoint speed; deviation from it is a feature")
    nominal_temp_c: float = Field(..., ge=-50, le=1000,
                                  description="Setpoint temperature")
    machine_age_days: float = Field(0.0, ge=0, le=40000)
    hours_since_maintenance: float = Field(0.0, ge=0, le=40000)
    tool_wear_min: float = Field(0.0, ge=0, le=5000)
    status: str = Field("RUNNING", pattern="^(RUNNING|IDLE|MAINTENANCE|FAULT)$")


class MachineUpdate(BaseModel):
    machine_type: str | None = Field(None, max_length=32)
    line: str | None = Field(None, max_length=16)
    nominal_spindle_rpm: float | None = Field(None, ge=0, le=100000)
    nominal_temp_c: float | None = Field(None, ge=-50, le=1000)
    machine_age_days: float | None = Field(None, ge=0, le=40000)
    hours_since_maintenance: float | None = Field(None, ge=0, le=40000)
    tool_wear_min: float | None = Field(None, ge=0, le=5000)
    status: str | None = Field(None, pattern="^(RUNNING|IDLE|MAINTENANCE|FAULT)$")


class MachineImport(BaseModel):
    """Bulk registration, e.g. from an asset-register export."""

    machines: list[MachineCreate] = Field(..., min_length=1, max_length=500)
    replace_existing: bool = Field(False, description="Update machines that already exist")
