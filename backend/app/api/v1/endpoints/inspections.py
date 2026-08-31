"""Inspection history, detail, explanation and ground-truth feedback."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import DbSession, Pagination
from app.schemas.inspection import (
    GroundTruthUpdate,
    InspectionDetail,
    InspectionOut,
)
from app.services import explain_service, inspection_service

router = APIRouter(prefix="/inspections", tags=["inspections"])


@router.get("", summary="Paginated, filterable inspection history")
def list_inspections(
    db: DbSession,
    page: Pagination,
    machine_id: str | None = Query(None),
    product_code: str | None = Query(None),
    batch_id: str | None = Query(None),
    shift: str | None = Query(None, pattern="^[ABC]$"),
    risk_band: str | None = Query(None, pattern="^(LOW|ELEVATED|HIGH|CRITICAL)$"),
    result: str | None = Query(None, pattern="^(PASS|FAIL)$"),
    hours: int | None = Query(None, ge=1, le=8760),
) -> dict:
    res = inspection_service.query(
        db, page, machine_id=machine_id, product_code=product_code,
        batch_id=batch_id, shift=shift, risk_band=risk_band,
        result=result, hours=hours,
    )
    res["items"] = [InspectionOut.model_validate(i).model_dump() for i in res["items"]]
    return res


@router.get("/latest", summary="Most recent inspections (dashboard feed)")
def latest(db: DbSession, limit: int = Query(25, ge=1, le=200),
           machine_id: str | None = Query(None)) -> list[dict]:
    rows = inspection_service.latest(db, limit=limit, machine_id=machine_id)
    return [InspectionOut.model_validate(r).model_dump() for r in rows]


@router.get("/{record_id}", response_model=InspectionDetail,
            summary="Full process snapshot for one part")
def detail(record_id: str, db: DbSession) -> dict:
    insp = inspection_service.get(db, record_id)
    data = InspectionDetail.model_validate(insp).model_dump()
    data["is_correct"] = insp.is_correct
    return data


@router.get("/{record_id}/explain", summary="Why was this part flagged?")
def explain(record_id: str, db: DbSession) -> dict:
    return explain_service.explain_inspection(db, record_id)


@router.patch("/{record_id}/ground-truth", response_model=InspectionOut,
              summary="Post metrology results back to close the loop")
def ground_truth(record_id: str, payload: GroundTruthUpdate, db: DbSession) -> dict:
    insp = inspection_service.set_ground_truth(
        db, record_id, payload.actual_defect,
        payload.defect_type, payload.defect_severity,
    )
    return InspectionOut.model_validate(insp).model_dump()
