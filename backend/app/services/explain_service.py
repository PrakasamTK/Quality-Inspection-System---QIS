"""Per-prediction explanations."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.services import inspection_service
from app.services.inference_service import get_inference_service


def explain_snapshot(snapshot: dict) -> dict:
    svc = get_inference_service()
    pred = svc.predict_one(snapshot, with_factors=True)
    return {
        "record_id": snapshot.get("record_id") or "adhoc",
        "defect_probability": pred["defect_probability"],
        "base_value": round(svc.base_value(snapshot), 5),
        "factors": pred["top_factors"],
        "narrative": svc.narrative(pred["defect_probability"], pred["top_factors"]),
    }


def explain_inspection(db: Session, record_id: str) -> dict:
    insp = inspection_service.get(db, record_id)
    snapshot = inspection_service.snapshot_of(insp)
    out = explain_snapshot(snapshot)
    out["record_id"] = record_id
    return out
