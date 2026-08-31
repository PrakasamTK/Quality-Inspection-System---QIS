"""Product schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ProductOut(ORMModel):
    product_code: str
    name: str
    nominal_hardness_hb: float
    tolerance_mm: float


class ProductQuality(BaseModel):
    product_code: str
    name: str
    inspected: int
    defects: int
    defect_rate: float
    mean_risk: float
    sigma_level: float


class ProductCreate(BaseModel):
    product_code: str = Field(..., min_length=1, max_length=16)
    name: str = Field(..., min_length=1, max_length=64)
    nominal_hardness_hb: float = Field(..., gt=0, le=2000)
    tolerance_mm: float = Field(..., gt=0, le=50,
                                description="Design tolerance; tighter parts are harder to hold")


class ProductUpdate(BaseModel):
    name: str | None = Field(None, max_length=64)
    nominal_hardness_hb: float | None = Field(None, gt=0, le=2000)
    tolerance_mm: float | None = Field(None, gt=0, le=50)
