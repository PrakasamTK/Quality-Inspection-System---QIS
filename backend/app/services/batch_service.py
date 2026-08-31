"""Batch roll-ups and disposition decisions."""

from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.models import Batch, Inspection
from app.utils.pagination import Page
from app.utils.stats import safe_div, sigma_level
from app.utils.time import utcnow


def upsert(db: Session, batch_id: str, machine_id: str, product_code: str,
           shift: str) -> Batch:
    b = db.scalar(select(Batch).where(Batch.batch_id == batch_id))
    if b is None:
        b = Batch(batch_id=batch_id, machine_id=machine_id,
                  product_code=product_code, shift=shift,
                  started_at=utcnow().replace(tzinfo=None), status="OPEN")
        db.add(b)
        db.flush()
    return b


def refresh(db: Session, batch_id: str) -> Batch | None:
    b = db.scalar(select(Batch).where(Batch.batch_id == batch_id))
    if b is None:
        return None
    row = db.execute(
        select(
            func.count(Inspection.id),
            func.sum(Inspection.predicted_defect),
            func.avg(Inspection.defect_probability),
        ).where(Inspection.batch_id == batch_id)
    ).one()
    b.parts_inspected = int(row[0] or 0)
    b.parts_failed = int(row[1] or 0)
    b.defect_rate = round(safe_div(b.parts_failed, b.parts_inspected), 5)
    b.mean_risk = round(float(row[2] or 0.0), 5)
    db.flush()
    return b


def query(db: Session, page: Page, *, machine_id: str | None = None,
          status: str | None = None, product_code: str | None = None) -> dict:
    def apply(stmt):
        if machine_id:
            stmt = stmt.where(Batch.machine_id == machine_id)
        if status:
            stmt = stmt.where(Batch.status == status)
        if product_code:
            stmt = stmt.where(Batch.product_code == product_code)
        return stmt

    total = int(db.scalar(apply(select(func.count(Batch.id)))) or 0)
    items = list(db.scalars(
        apply(select(Batch)).order_by(desc(Batch.started_at))
        .limit(page.limit).offset(page.offset)
    ))
    return {"items": items, "total": total, "limit": page.limit,
            "offset": page.offset, "has_more": page.offset + len(items) < total}


def get(db: Session, batch_id: str) -> Batch:
    b = db.scalar(select(Batch).where(Batch.batch_id == batch_id))
    if b is None:
        raise NotFoundError(f"Batch '{batch_id}' not found.")
    return b


def detail(db: Session, batch_id: str) -> dict:
    b = refresh(db, batch_id) or get(db, batch_id)
    worst = float(db.scalar(
        select(func.max(Inspection.defect_probability))
        .where(Inspection.batch_id == batch_id)
    ) or 0.0)
    top_type = db.scalar(
        select(Inspection.defect_type)
        .where(Inspection.batch_id == batch_id, Inspection.actual_defect == 1)
        .group_by(Inspection.defect_type)
        .order_by(desc(func.count(Inspection.id)))
        .limit(1)
    )
    data = {c.name: getattr(b, c.name) for c in b.__table__.columns}
    data.update({
        "worst_risk": round(worst, 5),
        "top_defect_type": top_type,
        "sigma_level": sigma_level(b.defect_rate),
    })
    return data


def decide(db: Session, batch_id: str, status: str, reason: str | None = None) -> Batch:
    b = get(db, batch_id)
    if b.status in {"ACCEPTED", "SCRAPPED"} and status != b.status:
        raise ValidationError(
            f"Batch '{batch_id}' is already {b.status} and cannot be changed."
        )
    b.status = status
    if status != "OPEN":
        b.ended_at = utcnow().replace(tzinfo=None)
    db.flush()
    return b
