"""Batch schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class BatchOut(ORMModel):
    batch_id: str
    machine_id: str
    product_code: str
    shift: str
    started_at: datetime
    ended_at: datetime | None
    parts_inspected: int
    parts_failed: int
    defect_rate: float
    mean_risk: float
    status: str


class BatchDetail(BatchOut):
    top_defect_type: str | None = None
    worst_risk: float = 0.0
    sigma_level: float = 0.0


class BatchDecision(BaseModel):
    status: str = Field(..., pattern="^(OPEN|ACCEPTED|QUARANTINED|SCRAPPED)$")
    reason: str | None = None
