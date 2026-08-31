"""Alert schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class AlertOut(ORMModel):
    alert_id: str
    raised_at: datetime
    machine_id: str
    kind: str
    severity: str
    message: str
    metric_name: str | None
    metric_value: float | None
    threshold: float | None
    related_record_id: str | None
    acknowledged: int
    acknowledged_at: datetime | None
    acknowledged_by: str | None


class AlertAck(BaseModel):
    acknowledged_by: str = Field("operator", max_length=32)


class AlertSummary(BaseModel):
    total: int
    open: int
    critical: int
    warning: int
    info: int
    by_kind: dict[str, int]
