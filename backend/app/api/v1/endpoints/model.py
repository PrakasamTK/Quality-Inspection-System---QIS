"""Model transparency: metadata, metrics, importance, thresholds, EDA."""

from __future__ import annotations

from fastapi import APIRouter, Body, Query

from app.api.deps import CostParams, DbSession
from app.schemas.model_info import (
    FeatureImportanceItem,
    ModelInfo,
    ThresholdSimulation,
)
from app.services import feature_service, model_service, threshold_service

router = APIRouter(prefix="/model", tags=["model"])


@router.get("/info", response_model=ModelInfo, summary="What is serving right now")
def info() -> dict:
    return model_service.info()


@router.get("/metrics", summary="Full offline evaluation metrics")
def metrics() -> dict:
    return model_service.metrics()


@router.get("/metrics/headline", summary="ROC-AUC / PR-AUC / precision / recall")
def headline() -> dict:
    return model_service.headline()


@router.get("/curves", summary="ROC, PR and calibration curve points")
def curves() -> dict:
    return model_service.curves()


@router.get("/training-curve", summary="Train vs. validation AUC per boosting round")
def training_curve() -> dict:
    return model_service.training_curve()


@router.get("/robustness", summary="Temporal-split robustness check")
def robustness() -> dict | None:
    return model_service.robustness()


@router.get("/hyperparameters", summary="Hyperparameters the model was trained with")
def hyperparameters() -> dict:
    return model_service.hyperparameters()


@router.get("/feature-importance", response_model=list[FeatureImportanceItem],
            summary="Global feature importance by gain")
def importance(top: int = Query(25, ge=5, le=100)) -> list[dict]:
    return feature_service.importance(top)


@router.get("/features", summary="Every feature the model consumes")
def features() -> dict:
    return {
        "features": feature_service.feature_catalogue(),
        "leakage_policy": feature_service.leakage_policy(),
    }


@router.get("/threshold/sweep", summary="Precision/recall/cost across all thresholds")
def sweep(costs: CostParams) -> list[dict]:
    cost_fn, cost_fp = costs
    return threshold_service.sweep(cost_fn, cost_fp)


@router.get("/threshold/optimal", response_model=ThresholdSimulation,
            summary="Cost-optimal threshold for the given cost ratio")
def optimal(costs: CostParams) -> dict:
    cost_fn, cost_fp = costs
    return threshold_service.optimal(cost_fn, cost_fp)


@router.post("/threshold/simulate", response_model=ThresholdSimulation,
             summary="What-if analysis for a candidate threshold")
def simulate(costs: CostParams,
             threshold: float = Body(..., embed=True, gt=0, lt=1)) -> dict:
    cost_fn, cost_fp = costs
    return threshold_service.simulate(threshold, cost_fn, cost_fp)


@router.post("/threshold", summary="Apply a new live decision threshold")
def apply_threshold(threshold: float = Body(..., embed=True, gt=0, lt=1)) -> dict:
    return threshold_service.apply_threshold(threshold)


@router.get("/eda", summary="Dataset EDA report")
def eda() -> dict:
    return model_service.eda()


@router.get("/registry", summary="Model registry history")
def registry(db: DbSession) -> list[dict]:
    return [r.to_dict() for r in model_service.registry(db)]


@router.post("/reload", response_model=ModelInfo,
             summary="Hot-reload artifacts from disk after retraining")
def reload_model(db: DbSession) -> dict:
    return model_service.reload_model(db)
