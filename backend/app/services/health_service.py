"""Liveness / readiness reporting."""

from __future__ import annotations

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Alert, Inspection, Machine
from app.services.inference_service import get_inference_service
from app.utils.time import iso, utcnow

_STARTED_AT = utcnow()


def liveness() -> dict:
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


def readiness(db: Session) -> dict:
    svc = get_inference_service()
    checks = {}

    try:
        db.execute(text("SELECT 1"))
        checks["database"] = {"ok": True, "url_scheme": settings.DATABASE_URL.split(":")[0]}
    except Exception as exc:  # pragma: no cover
        checks["database"] = {"ok": False, "error": str(exc)}

    checks["model"] = {
        "ok": svc.is_loaded,
        "version": svc.model_version,
        "threshold": svc.threshold,
        "features": len(svc.feature_names),
    }
    checks["artifacts"] = {
        "model_json": settings.model_path.exists(),
        "model_meta_json": settings.model_meta_path.exists(),
        "metrics_json": settings.metrics_path.exists(),
        "eda_report_json": settings.eda_path.exists(),
    }

    ready = all(c.get("ok", True) for c in checks.values() if isinstance(c, dict))
    return {"status": "ready" if ready else "degraded", "checks": checks}


def stats(db: Session) -> dict:
    svc = get_inference_service()
    uptime = (utcnow() - _STARTED_AT).total_seconds()
    return {
        "started_at": iso(_STARTED_AT),
        "uptime_seconds": round(uptime, 1),
        "environment": settings.ENV,
        "counts": {
            "machines": int(db.scalar(select(func.count(Machine.id))) or 0),
            "inspections": int(db.scalar(select(func.count(Inspection.id))) or 0),
            "alerts": int(db.scalar(select(func.count(Alert.id))) or 0),
        },
        "inference": svc.latency_stats(),
        "simulator_enabled": settings.SIMULATOR_ENABLED,
    }
