"""Dashboard analytics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import CostParams, DbSession, WindowHours
from app.schemas.analytics import (
    ConfusionMatrixOut,
    ControlChartPoint,
    CostImpact,
    KpiSnapshot,
    LiveScoreboard,
    ParetoItem,
    RiskDistributionBin,
    TrendPoint,
)
from app.schemas.common import RateByKey
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/kpis", response_model=KpiSnapshot, summary="Headline KPI tiles")
def kpis(db: DbSession, hours: WindowHours) -> dict:
    return analytics_service.kpis(db, hours)


@router.get("/scoreboard", response_model=LiveScoreboard,
            summary="Everything the live dashboard needs in one round trip")
def scoreboard(db: DbSession, hours: WindowHours) -> dict:
    return analytics_service.scoreboard(db, hours)


@router.get("/trend", response_model=list[TrendPoint], summary="Defect rate over time")
def trend(db: DbSession, hours: WindowHours,
          bucket: str = Query("hour", pattern="^(hour|day)$")) -> list[dict]:
    return analytics_service.trend(db, hours, bucket)


@router.get("/by-machine", response_model=list[RateByKey], summary="Defect rate by machine")
def by_machine(db: DbSession, hours: WindowHours) -> list[dict]:
    return analytics_service.by_machine(db, hours)


@router.get("/by-shift", response_model=list[RateByKey], summary="Defect rate by shift")
def by_shift(db: DbSession, hours: WindowHours) -> list[dict]:
    return analytics_service.by_shift(db, hours)


@router.get("/by-product", response_model=list[RateByKey], summary="Defect rate by product")
def by_product(db: DbSession, hours: WindowHours) -> list[dict]:
    return analytics_service.by_product(db, hours)


@router.get("/risk-distribution", response_model=list[RiskDistributionBin],
            summary="Histogram of predicted defect probabilities")
def risk_distribution(db: DbSession, hours: WindowHours,
                      bins: int = Query(20, ge=5, le=50)) -> list[dict]:
    return analytics_service.risk_distribution(db, hours, bins)


@router.get("/pareto", response_model=list[ParetoItem],
            summary="Pareto of confirmed defect types")
def pareto(db: DbSession, hours: WindowHours) -> list[dict]:
    return analytics_service.defect_pareto(db, hours)


@router.get("/control-chart", response_model=list[ControlChartPoint],
            summary="SPC p-chart with 3-sigma control limits")
def control_chart(db: DbSession, hours: WindowHours,
                  bucket: str = Query("hour", pattern="^(hour|day)$")) -> list[dict]:
    return analytics_service.control_chart(db, hours, bucket)


@router.get("/confusion-matrix", response_model=ConfusionMatrixOut,
            summary="Live confusion matrix over parts with metrology results")
def confusion_matrix(db: DbSession, hours: WindowHours) -> dict:
    return analytics_service.confusion_matrix(db, hours)


@router.get("/cost-impact", response_model=CostImpact,
            summary="Model cost vs. inspect-none / inspect-all baselines")
def cost_impact(db: DbSession, hours: WindowHours, costs: CostParams) -> dict:
    cost_fn, cost_fp = costs
    return analytics_service.cost_impact(db, hours, cost_fn, cost_fp)
