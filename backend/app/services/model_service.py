"""Everything the Model Insights page needs."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ArtifactMissingError
from app.models import ModelRegistryEntry
from app.services.inference_service import get_inference_service
from app.utils.time import iso, utcnow


def info() -> dict:
    svc = get_inference_service()
    m = svc.meta
    return {
        "model_version": m.get("model_version", "unknown"),
        "model_type": m.get("model_type", "XGBClassifier"),
        "trained_at": m.get("trained_at", ""),
        "xgboost_version": m.get("xgboost_version", ""),
        "n_features": m.get("n_features", len(svc.feature_names)),
        "dataset_rows": m.get("dataset_rows", 0),
        "dataset_defect_rate": m.get("dataset_defect_rate", 0.0),
        "decision_threshold": svc.threshold,
        "split_strategy": (m.get("split") or {}).get("strategy", "random"),
        "loaded": svc.is_loaded,
        "loaded_at": iso(svc.loaded_at),
        "dataset": m.get("dataset", settings.DATASET),
        "dataset_label": m.get("dataset_label", settings.dataset_label),
    }


def metrics() -> dict:
    svc = get_inference_service()
    if not svc.metrics:
        raise ArtifactMissingError("metrics.json not found — retrain the model.")
    return svc.metrics


def headline() -> dict:
    return metrics().get("headline", {})


def curves() -> dict:
    return metrics().get("curves", {})


def threshold_sweep() -> list[dict]:
    return metrics().get("threshold_sweep", [])


def robustness() -> dict | None:
    return metrics().get("robustness")


def hyperparameters() -> dict:
    return get_inference_service().meta.get("hyperparameters", {})


def training_curve() -> dict:
    return metrics().get("evals_result", {})


def eda() -> dict:
    path = settings.eda_path
    if not path.exists():
        raise ArtifactMissingError(
            "eda_report.json not found — run `python ml/eda.py`."
        )
    return json.loads(path.read_text())


def register(db: Session) -> ModelRegistryEntry:
    """Record the currently-serving model in the registry table."""
    svc = get_inference_service()
    h = svc.metrics.get("headline", {})
    for row in db.scalars(select(ModelRegistryEntry).where(ModelRegistryEntry.is_active == 1)):
        row.is_active = 0

    from datetime import datetime

    trained = svc.meta.get("trained_at")
    try:
        trained_dt = datetime.fromisoformat(trained).replace(tzinfo=None)
    except Exception:
        trained_dt = utcnow().replace(tzinfo=None)

    entry = ModelRegistryEntry(
        model_version=svc.model_version,
        model_type=svc.meta.get("model_type", "XGBClassifier"),
        trained_at=trained_dt,
        loaded_at=utcnow().replace(tzinfo=None),
        roc_auc=float(h.get("roc_auc", 0.0)),
        pr_auc=float(h.get("pr_auc", 0.0)),
        precision=float(h.get("precision", 0.0)),
        recall=float(h.get("recall", 0.0)),
        decision_threshold=svc.threshold,
        n_features=len(svc.feature_names),
        is_active=1,
        notes=f"Loaded from {settings.model_path.name}",
    )
    db.add(entry)
    db.flush()
    return entry


def registry(db: Session) -> list[ModelRegistryEntry]:
    return list(db.scalars(
        select(ModelRegistryEntry).order_by(ModelRegistryEntry.loaded_at.desc())
    ))


def reload_model(db: Session | None = None) -> dict:
    svc = get_inference_service()
    svc.load()
    if db is not None:
        register(db)
    return info()
