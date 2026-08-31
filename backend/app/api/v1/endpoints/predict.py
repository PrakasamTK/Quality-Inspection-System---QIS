"""Inference endpoints — the core of the service."""

from __future__ import annotations

from fastapi import APIRouter, Query
from sqlalchemy import desc, select

from app.api.deps import DbSession, Inference, Pagination
from app.models import PredictionAudit
from app.schemas.prediction import (
    AuditEntry,
    BatchPredictionRequest,
    BatchPredictionResponse,
    ExplainResponse,
    PredictionResponse,
    ProcessSnapshot,
)
from app.services import alert_service, explain_service, inspection_service
from app.ws import channels

router = APIRouter(prefix="/predict", tags=["prediction"])


def _to_response(snapshot: dict, pred: dict) -> dict:
    return {
        "record_id": snapshot.get("record_id") or "adhoc",
        "machine_id": snapshot["machine_id"],
        "product_code": snapshot["product_code"],
        **pred,
    }


@router.post("", response_model=PredictionResponse,
             summary="Score a single part")
async def predict(payload: ProcessSnapshot, db: DbSession, svc: Inference,
                  persist: bool = Query(False, description="Store as an inspection")) -> dict:
    snapshot = payload.model_dump()
    pred = svc.predict_one(snapshot, with_factors=True)

    if persist:
        insp = inspection_service.record(db, snapshot, pred, source="api")
        snapshot["record_id"] = insp.record_id
        for alert in alert_service.evaluate(db, snapshot, pred):
            await channels.publish_alert({
                "alert_id": alert.alert_id, "machine_id": alert.machine_id,
                "kind": alert.kind, "severity": alert.severity,
                "message": alert.message, "raised_at": alert.raised_at.isoformat(),
            })
        await channels.publish_inspection({
            "record_id": insp.record_id,
            "inspected_at": insp.inspected_at.isoformat(),
            "machine_id": insp.machine_id,
            "product_code": insp.product_code,
            "batch_id": insp.batch_id,
            "shift": insp.shift,
            "defect_probability": insp.defect_probability,
            "predicted_defect": insp.predicted_defect,
            "verdict": pred["verdict"],
            "risk_band": insp.risk_band,
            "threshold_used": insp.threshold_used,
            "inference_ms": insp.inference_ms,
            "actual_defect": None,
            "top_factors": pred["top_factors"][:3],
            "recommendation": pred["recommendation"],
        })

    return _to_response(snapshot, pred)


@router.post("/batch", response_model=BatchPredictionResponse,
             summary="Score up to 1000 parts in one call")
def predict_batch(payload: BatchPredictionRequest, db: DbSession, svc: Inference) -> dict:
    snapshots = [item.model_dump() for item in payload.items]
    preds = svc.predict(snapshots, with_factors=False)

    results = []
    for snap, pred in zip(snapshots, preds):
        if payload.persist:
            insp = inspection_service.record(db, snap, pred, source="batch")
            snap["record_id"] = insp.record_id
        results.append(_to_response(snap, pred))

    probs = [r["defect_probability"] for r in results]
    flagged = sum(1 for r in results if r["predicted_defect"])
    return {
        "summary": {
            "count": len(results),
            "predicted_defects": flagged,
            "predicted_defect_rate": round(flagged / max(len(results), 1), 5),
            "mean_probability": round(sum(probs) / max(len(probs), 1), 5),
            "max_probability": round(max(probs) if probs else 0.0, 5),
            "total_inference_ms": round(sum(r["inference_ms"] for r in results), 3),
        },
        "results": results,
    }


@router.post("/explain", response_model=ExplainResponse,
             summary="SHAP explanation for an ad-hoc snapshot")
def explain(payload: ProcessSnapshot) -> dict:
    return explain_service.explain_snapshot(payload.model_dump())


@router.get("/audit", summary="Prediction audit trail")
def audit(db: DbSession, page: Pagination,
          machine_id: str | None = Query(None),
          source: str | None = Query(None)) -> dict:
    stmt = select(PredictionAudit)
    if machine_id:
        stmt = stmt.where(PredictionAudit.machine_id == machine_id)
    if source:
        stmt = stmt.where(PredictionAudit.source == source)
    rows = list(db.scalars(
        stmt.order_by(desc(PredictionAudit.created_at))
        .limit(page.limit).offset(page.offset)
    ))
    return {
        "items": [AuditEntry.model_validate(r).model_dump() for r in rows],
        "total": len(rows), "limit": page.limit, "offset": page.offset,
        "has_more": len(rows) == page.limit,
    }
