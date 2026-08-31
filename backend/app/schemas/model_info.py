"""Model metadata / metrics schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ModelInfo(BaseModel):
    model_version: str
    model_type: str
    trained_at: str
    xgboost_version: str
    n_features: int
    dataset_rows: int
    dataset_defect_rate: float
    decision_threshold: float
    split_strategy: str
    loaded: bool
    loaded_at: str | None = None
    dataset: str = "synthetic"
    dataset_label: str = ""


class HeadlineMetrics(BaseModel):
    roc_auc: float
    pr_auc: float
    precision: float
    recall: float
    f1: float
    threshold: float


class FeatureImportanceItem(BaseModel):
    feature: str
    gain: float
    normalized: float


class CurvePoint(BaseModel):
    x: float
    y: float


class CalibrationPoint(BaseModel):
    bin: float
    predicted: float
    observed: float
    count: int


class ModelMetrics(BaseModel):
    model_version: str
    primary_split: str
    headline: HeadlineMetrics
    test: dict[str, Any]
    validation: dict[str, Any]
    train: dict[str, Any]
    robustness: dict[str, Any] | None = None


class ThresholdSweepItem(BaseModel):
    threshold: float
    precision: float
    recall: float
    f1: float
    cost: float
    tp: int
    fp: int
    fn: int
    tn: int


class ThresholdSimulation(BaseModel):
    threshold: float
    cost_false_negative: float
    cost_false_positive: float
    precision: float
    recall: float
    f1: float
    expected_cost: float
    missed_defects: int
    false_alarms: int
    is_current: bool
