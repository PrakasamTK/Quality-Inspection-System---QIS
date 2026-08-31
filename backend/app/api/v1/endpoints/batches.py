"""Production batches and disposition decisions."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import DbSession, Pagination
from app.schemas.batch import BatchDecision, BatchDetail, BatchOut
from app.services import batch_service

router = APIRouter(prefix="/batches", tags=["batches"])


@router.get("", summary="Paginated batch list")
def list_batches(db: DbSession, page: Pagination,
                 machine_id: str | None = Query(None),
                 product_code: str | None = Query(None),
                 status: str | None = Query(None)) -> dict:
    res = batch_service.query(db, page, machine_id=machine_id,
                              product_code=product_code, status=status)
    res["items"] = [BatchOut.model_validate(b).model_dump() for b in res["items"]]
    return res


@router.get("/{batch_id}", response_model=BatchDetail,
            summary="Batch roll-up with sigma level and worst-case risk")
def batch_detail(batch_id: str, db: DbSession) -> dict:
    return batch_service.detail(db, batch_id)


@router.patch("/{batch_id}/decision", response_model=BatchOut,
              summary="Accept, quarantine or scrap a batch")
def decide(batch_id: str, payload: BatchDecision, db: DbSession):
    return batch_service.decide(db, batch_id, payload.status, payload.reason)
