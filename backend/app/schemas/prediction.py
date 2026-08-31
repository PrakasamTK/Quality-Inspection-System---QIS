"""Request / response contracts for the inference endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ORMModel


class ProcessSnapshot(BaseModel):
    """The process/sensor readings available at prediction time.

    Deliberately excludes metrology (surface roughness, dimensional deviation)
    — those are measured after the part exists and would leak the label.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "machine_id": "M-01",
                "product_code": "PRD-1002",
                "shift": "B",
                "spindle_speed_rpm": 8250.0,
                "feed_rate_mm_min": 205.0,
                "cutting_force_n": 480.0,
                "vibration_rms_mm_s": 2.4,
                "tool_wear_min": 128.0,
                "spindle_temp_c": 71.5,
                "coolant_temp_c": 34.0,
                "coolant_flow_lpm": 7.2,
                "hydraulic_pressure_bar": 158.0,
                "ambient_temp_c": 31.0,
                "ambient_humidity_pct": 74.0,
                "power_consumption_kw": 9.1,
                "cycle_time_s": 101.0,
                "material_hardness_hb": 252.0,
                "machine_age_days": 780.0,
                "hours_since_maintenance": 190.0,
            }
        }
    )

    machine_id: str = Field(..., description="Your asset tag for the machine")
    product_code: str = Field(..., description="Product / part code")

    # Optional overrides. Supplied inline, these let you score a machine or a
    # product that is not registered yet — useful for a new asset on day one,
    # or for a what-if before the asset register is updated.
    machine_type: str | None = Field(None, description="Overrides the registry")
    nominal_spindle_rpm: float | None = Field(None, ge=0, le=100000)
    nominal_temp_c: float | None = Field(None, ge=-50, le=1000)
    tolerance_mm: float | None = Field(None, gt=0, le=50)
    line: str | None = None
    shift: str = Field("A", pattern="^[ABC]$")
    operator_id: str | None = None
    batch_id: str | None = None
    record_id: str | None = None
    timestamp: datetime | None = None

    spindle_speed_rpm: float = Field(..., gt=0, le=40000)
    feed_rate_mm_min: float | None = Field(None, gt=0, le=2000)
    cutting_force_n: float | None = Field(None, ge=0, le=5000)

    # Rotating-machinery datasets report torque rather than cutting force.
    # Supplying it unlocks the power / cooling-burden / strain features.
    torque_nm: float | None = Field(None, ge=0, le=1000)
    overstrain_limit_nm_min: float | None = Field(None, gt=0, le=1_000_000)
    vibration_rms_mm_s: float | None = Field(None, ge=0, le=50)
    tool_wear_min: float = Field(..., ge=0, le=1000)
    spindle_temp_c: float = Field(..., ge=-20, le=500)
    coolant_temp_c: float | None = Field(None, ge=-20, le=200)
    coolant_flow_lpm: float | None = Field(None, ge=0, le=200)
    hydraulic_pressure_bar: float | None = Field(None, ge=0, le=600)
    ambient_temp_c: float = Field(..., ge=-30, le=70)
    ambient_humidity_pct: float | None = Field(None, ge=0, le=100)
    power_consumption_kw: float | None = Field(None, ge=0, le=500)
    cycle_time_s: float | None = Field(None, gt=0, le=3600)
    material_hardness_hb: float | None = Field(None, gt=0, le=900)
    machine_age_days: float | None = Field(None, ge=0, le=20000)
    hours_since_maintenance: float = Field(0.0, ge=0, le=20000)


class ContributingFactor(BaseModel):
    feature: str = Field(..., description="Human-readable driver name")
    value: float
    contribution: float = Field(..., description="Signed SHAP contribution to log-odds")
    direction: str = Field(..., description="INCREASES_RISK / REDUCES_RISK")


class PredictionResponse(BaseModel):
    record_id: str
    machine_id: str
    product_code: str
    defect_probability: float = Field(..., ge=0, le=1)
    predicted_defect: bool
    verdict: str = Field(..., description="PASS / FAIL")
    risk_band: str
    threshold_used: float
    confidence: float = Field(..., description="Distance from the decision boundary, 0-1")
    model_version: str
    inference_ms: float
    top_factors: list[ContributingFactor] = Field(default_factory=list)
    recommendation: str


class BatchPredictionRequest(BaseModel):
    items: list[ProcessSnapshot] = Field(..., min_length=1, max_length=1000)
    persist: bool = Field(False, description="Store results as inspections")


class BatchPredictionSummary(BaseModel):
    count: int
    predicted_defects: int
    predicted_defect_rate: float
    mean_probability: float
    max_probability: float
    total_inference_ms: float


class BatchPredictionResponse(BaseModel):
    summary: BatchPredictionSummary
    results: list[PredictionResponse]


class ExplainResponse(BaseModel):
    record_id: str
    defect_probability: float
    base_value: float = Field(..., description="Model log-odds intercept")
    factors: list[ContributingFactor]
    narrative: str


class AuditEntry(ORMModel):
    id: int
    created_at: datetime
    record_id: str | None
    source: str
    machine_id: str | None
    model_version: str
    defect_probability: float
    predicted_defect: int
    inference_ms: float
    payload_digest: str
