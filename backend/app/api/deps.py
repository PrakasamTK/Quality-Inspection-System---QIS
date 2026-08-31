"""Shared FastAPI dependencies."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.inference_service import InferenceService, get_inference_service
from app.utils.pagination import Page, pagination

DbSession = Annotated[Session, Depends(get_db)]
Pagination = Annotated[Page, Depends(pagination)]
Inference = Annotated[InferenceService, Depends(get_inference_service)]


def window_hours(
    hours: int = Query(24, ge=1, le=8760, description="Look-back window in hours")
) -> int:
    return hours


WindowHours = Annotated[int, Depends(window_hours)]


def cost_params(
    cost_fn: float = Query(10.0, ge=0, description="Cost of a missed defect"),
    cost_fp: float = Query(1.0, ge=0, description="Cost of a false alarm"),
) -> tuple[float, float]:
    return cost_fn, cost_fp


CostParams = Annotated[tuple[float, float], Depends(cost_params)]
