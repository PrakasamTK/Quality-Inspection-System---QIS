"""Analytics / dashboard schemas."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import RateByKey


class KpiSnapshot(BaseModel):
    window_hours: int
    inspected: int
    defects_predicted: int
    defects_actual: int
    predicted_defect_rate: float
    actual_defect_rate: float
    first_pass_yield: float
    mean_risk: float
    p95_risk: float
    sigma_level: float
    open_alerts: int
    machines_running: int
    machines_total: int
    throughput_per_hour: float
    mean_inference_ms: float


class TrendPoint(BaseModel):
    bucket: str
    inspected: int
    defects: int
    defect_rate: float
    mean_risk: float


class ParetoItem(BaseModel):
    label: str
    count: int
    share: float
    cumulative_share: float


class RiskDistributionBin(BaseModel):
    lower: float
    upper: float
    count: int


class ControlChartPoint(BaseModel):
    bucket: str
    value: float
    center: float
    ucl: float
    lcl: float
    out_of_control: bool


class LiveScoreboard(BaseModel):
    kpis: KpiSnapshot
    by_machine: list[RateByKey]
    by_shift: list[RateByKey]
    by_product: list[RateByKey]
    risk_distribution: list[RiskDistributionBin]
    defect_pareto: list[ParetoItem]
    trend: list[TrendPoint]


class ConfusionMatrixOut(BaseModel):
    tn: int
    fp: int
    fn: int
    tp: int
    precision: float
    recall: float
    f1: float
    accuracy: float
    evaluated: int


class CostImpact(BaseModel):
    window_hours: int
    cost_false_negative: float
    cost_false_positive: float
    missed_defects: int
    false_alarms: int
    model_cost: float
    baseline_cost_inspect_none: float
    baseline_cost_inspect_all: float
    savings_vs_inspect_none: float
    savings_pct: float
