"""Creating, querying and closing the loop on inspections."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import Select, desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import Inspection, PredictionAudit
from app.services import machine_service
from app.services.inference_service import get_inference_service
from app.utils.pagination import Page
from app.utils.time import hours_ago, utcnow

PROCESS_FIELDS = [
    "spindle_speed_rpm", "feed_rate_mm_min", "cutting_force_n", "vibration_rms_mm_s",
    "tool_wear_min", "spindle_temp_c", "coolant_temp_c", "coolant_flow_lpm",
    "hydraulic_pressure_bar", "ambient_temp_c", "ambient_humidity_pct",
    "power_consumption_kw", "cycle_time_s", "material_hardness_hb",
    "hours_since_maintenance", "torque_nm",
]


def _measured(snapshot: dict, field: str) -> float | None:
    """None when the plant does not measure this signal — never 0.0."""
    value = snapshot.get(field)
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return None if num != num else num   # NaN -> NULL


def _next_record_id(db: Session) -> str:
    n = int(db.scalar(select(func.count(Inspection.id))) or 0)
    return f"QIS-LIVE-{n + 1:07d}"


def record(db: Session, snapshot: dict, prediction: dict, *,
           source: str = "api",
           actual_defect: int | None = None,
           defect_type: str | None = None,
           defect_severity: str | None = None) -> Inspection:
    """Persist one scored part plus its audit row."""
    record_id = snapshot.get("record_id") or _next_record_id(db)
    ts = snapshot.get("timestamp") or utcnow()
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts)
    ts = ts.replace(tzinfo=None)

    machine = machine_service.touch(
        db,
        snapshot["machine_id"],
        tool_wear=snapshot.get("tool_wear_min"),
        hours_since_maintenance=snapshot.get("hours_since_maintenance"),
        failed=bool(prediction["predicted_defect"]),
    )

    insp = Inspection(
        record_id=record_id,
        inspected_at=ts,
        machine_pk=machine.id if machine else None,
        machine_id=snapshot["machine_id"],
        batch_id=snapshot.get("batch_id") or "B-UNASSIGNED",
        product_code=snapshot["product_code"],
        operator_id=snapshot.get("operator_id") or "OP-000",
        shift=snapshot.get("shift") or "A",
        defect_probability=prediction["defect_probability"],
        predicted_defect=int(prediction["predicted_defect"]),
        risk_band=prediction["risk_band"],
        threshold_used=prediction["threshold_used"],
        model_version=prediction["model_version"],
        inference_ms=prediction["inference_ms"],
        actual_defect=actual_defect,
        defect_type=defect_type,
        defect_severity=defect_severity,
        inspection_result=None if actual_defect is None else ("FAIL" if actual_defect else "PASS"),
        **{f: _measured(snapshot, f) for f in PROCESS_FIELDS},
    )
    db.add(insp)

    svc = get_inference_service()
    db.add(PredictionAudit(
        created_at=utcnow(),
        record_id=record_id,
        source=source,
        machine_id=snapshot["machine_id"],
        model_version=prediction["model_version"],
        threshold_used=prediction["threshold_used"],
        defect_probability=prediction["defect_probability"],
        predicted_defect=int(prediction["predicted_defect"]),
        inference_ms=prediction["inference_ms"],
        payload_digest=svc.digest(snapshot),
        payload_snapshot=json.dumps(snapshot, default=str)[:4000],
    ))
    db.flush()
    return insp


def _filtered(stmt: Select, *, machine_id: str | None = None,
              product_code: str | None = None, shift: str | None = None,
              risk_band: str | None = None, result: str | None = None,
              batch_id: str | None = None, hours: int | None = None) -> Select:
    if machine_id:
        stmt = stmt.where(Inspection.machine_id == machine_id)
    if product_code:
        stmt = stmt.where(Inspection.product_code == product_code)
    if shift:
        stmt = stmt.where(Inspection.shift == shift)
    if risk_band:
        stmt = stmt.where(Inspection.risk_band == risk_band)
    if batch_id:
        stmt = stmt.where(Inspection.batch_id == batch_id)
    if result == "FAIL":
        stmt = stmt.where(Inspection.predicted_defect == 1)
    elif result == "PASS":
        stmt = stmt.where(Inspection.predicted_defect == 0)
    if hours:
        stmt = stmt.where(Inspection.inspected_at >= hours_ago(hours).replace(tzinfo=None))
    return stmt


def query(db: Session, page: Page, **filters: Any) -> dict:
    base = _filtered(select(Inspection), **filters)
    total = int(db.scalar(
        _filtered(select(func.count(Inspection.id)), **filters)
    ) or 0)
    items = list(db.scalars(
        base.order_by(desc(Inspection.inspected_at))
        .limit(page.limit).offset(page.offset)
    ))
    return {"items": items, "total": total, "limit": page.limit,
            "offset": page.offset, "has_more": page.offset + len(items) < total}


def get(db: Session, record_id: str) -> Inspection:
    insp = db.scalar(select(Inspection).where(Inspection.record_id == record_id))
    if insp is None:
        raise NotFoundError(f"Inspection '{record_id}' not found.")
    return insp


def latest(db: Session, limit: int = 25, machine_id: str | None = None) -> list[Inspection]:
    stmt = select(Inspection)
    if machine_id:
        stmt = stmt.where(Inspection.machine_id == machine_id)
    return list(db.scalars(stmt.order_by(desc(Inspection.inspected_at)).limit(limit)))


def set_ground_truth(db: Session, record_id: str, actual_defect: int,
                     defect_type: str | None = None,
                     defect_severity: str | None = None) -> Inspection:
    """Close the loop when metrology comes back — this is what makes the
    live confusion matrix (and any future retraining) possible."""
    insp = get(db, record_id)
    insp.actual_defect = int(actual_defect)
    insp.defect_type = defect_type if actual_defect else "NONE"
    insp.defect_severity = defect_severity if actual_defect else "NONE"
    insp.inspection_result = "FAIL" if actual_defect else "PASS"
    db.flush()
    return insp


def snapshot_of(insp: Inspection) -> dict:
    """Rebuild the model input from a stored inspection (used by /explain)."""
    return {
        "record_id": insp.record_id,
        "machine_id": insp.machine_id,
        "product_code": insp.product_code,
        "shift": insp.shift,
        "operator_id": insp.operator_id,
        "batch_id": insp.batch_id,
        "timestamp": insp.inspected_at,
        "machine_age_days": (insp.machine.machine_age_days if insp.machine else 500.0),
        **{f: getattr(insp, f) for f in PROCESS_FIELDS if getattr(insp, f) is not None},
    }
