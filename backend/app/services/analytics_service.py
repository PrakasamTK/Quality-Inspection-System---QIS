"""Dashboard analytics — KPIs, trends, Pareto, SPC and cost impact.

All aggregation is pushed into SQL rather than pulled into Python. On SQLite
with a few hundred thousand inspections that is the difference between a
dashboard that feels instant and one that does not.
"""

from __future__ import annotations

from sqlalchemy import Float, case, cast, func, select
from sqlalchemy.orm import Session

from app.models import Alert, Inspection, Machine
from app.utils.stats import mean, safe_div, sigma_level, stdev
from app.utils.time import hours_ago

_BUCKETS = {"hour": "%Y-%m-%d %H:00", "day": "%Y-%m-%d", "shift": "%Y-%m-%d %H"}


def _since(hours: int):
    return hours_ago(hours).replace(tzinfo=None)


def kpis(db: Session, hours: int = 24) -> dict:
    since = _since(hours)
    row = db.execute(
        select(
            func.count(Inspection.id),
            func.sum(Inspection.predicted_defect),
            func.sum(case((Inspection.actual_defect == 1, 1), else_=0)),
            func.sum(case((Inspection.actual_defect.isnot(None), 1), else_=0)),
            func.avg(Inspection.defect_probability),
            func.avg(Inspection.inference_ms),
        ).where(Inspection.inspected_at >= since)
    ).one()

    inspected = int(row[0] or 0)
    predicted = int(row[1] or 0)
    actual = int(row[2] or 0)
    labelled = int(row[3] or 0)
    mean_risk = float(row[4] or 0.0)
    mean_ms = float(row[5] or 0.0)

    probs = [
        float(p) for p in db.scalars(
            select(Inspection.defect_probability)
            .where(Inspection.inspected_at >= since)
            .order_by(Inspection.defect_probability)
        )
    ]
    p95 = probs[int(len(probs) * 0.95)] if probs else 0.0

    open_alerts = int(db.scalar(
        select(func.count(Alert.id)).where(Alert.acknowledged == 0)
    ) or 0)
    running = int(db.scalar(
        select(func.count(Machine.id)).where(Machine.status == "RUNNING")
    ) or 0)
    total_machines = int(db.scalar(select(func.count(Machine.id))) or 0)

    predicted_rate = safe_div(predicted, inspected)
    actual_rate = safe_div(actual, labelled)

    return {
        "window_hours": hours,
        "inspected": inspected,
        "defects_predicted": predicted,
        "defects_actual": actual,
        "predicted_defect_rate": round(predicted_rate, 5),
        "actual_defect_rate": round(actual_rate, 5),
        "first_pass_yield": round(1.0 - predicted_rate, 5),
        "mean_risk": round(mean_risk, 5),
        "p95_risk": round(p95, 5),
        "sigma_level": sigma_level(actual_rate or predicted_rate),
        "open_alerts": open_alerts,
        "machines_running": running,
        "machines_total": total_machines,
        "throughput_per_hour": round(safe_div(inspected, hours), 2),
        "mean_inference_ms": round(mean_ms, 3),
    }


def _rate_by(db: Session, column, hours: int, limit: int = 50) -> list[dict]:
    since = _since(hours)
    rows = db.execute(
        select(
            column,
            func.count(Inspection.id),
            func.sum(Inspection.predicted_defect),
        )
        .where(Inspection.inspected_at >= since)
        .group_by(column)
        .order_by(func.count(Inspection.id).desc())
        .limit(limit)
    ).all()
    return [
        {
            "key": str(k),
            "inspected": int(n or 0),
            "defects": int(d or 0),
            "defect_rate": round(safe_div(int(d or 0), int(n or 0)), 5),
        }
        for k, n, d in rows
    ]


def by_machine(db: Session, hours: int = 24) -> list[dict]:
    return _rate_by(db, Inspection.machine_id, hours)


def by_shift(db: Session, hours: int = 24) -> list[dict]:
    return _rate_by(db, Inspection.shift, hours)


def by_product(db: Session, hours: int = 24) -> list[dict]:
    return _rate_by(db, Inspection.product_code, hours)


def by_risk_band(db: Session, hours: int = 24) -> list[dict]:
    return _rate_by(db, Inspection.risk_band, hours)


def trend(db: Session, hours: int = 24, bucket: str = "hour") -> list[dict]:
    fmt = _BUCKETS.get(bucket, _BUCKETS["hour"])
    label = func.strftime(fmt, Inspection.inspected_at)
    rows = db.execute(
        select(
            label,
            func.count(Inspection.id),
            func.sum(Inspection.predicted_defect),
            func.avg(Inspection.defect_probability),
        )
        .where(Inspection.inspected_at >= _since(hours))
        .group_by(label)
        .order_by(label)
    ).all()
    return [
        {
            "bucket": str(b),
            "inspected": int(n or 0),
            "defects": int(d or 0),
            "defect_rate": round(safe_div(int(d or 0), int(n or 0)), 5),
            "mean_risk": round(float(r or 0.0), 5),
        }
        for b, n, d, r in rows
    ]


def risk_distribution(db: Session, hours: int = 24, bins: int = 20) -> list[dict]:
    step = 1.0 / bins
    bucket = func.min(
        cast(Inspection.defect_probability / step, Float), float(bins - 1)
    )
    rows = db.execute(
        select(func.cast(Inspection.defect_probability / step, Float),
               func.count(Inspection.id))
        .where(Inspection.inspected_at >= _since(hours))
        .group_by(func.cast(Inspection.defect_probability / step, Float))
    ).all()

    counts = [0] * bins
    for idx, n in rows:
        i = min(int(idx or 0), bins - 1)
        counts[i] += int(n or 0)
    return [
        {"lower": round(i * step, 3), "upper": round((i + 1) * step, 3), "count": c}
        for i, c in enumerate(counts)
    ]


def defect_pareto(db: Session, hours: int = 24) -> list[dict]:
    rows = db.execute(
        select(Inspection.defect_type, func.count(Inspection.id))
        .where(Inspection.inspected_at >= _since(hours),
               Inspection.actual_defect == 1,
               Inspection.defect_type.isnot(None),
               Inspection.defect_type != "NONE")
        .group_by(Inspection.defect_type)
        .order_by(func.count(Inspection.id).desc())
    ).all()
    total = sum(int(n or 0) for _, n in rows) or 1
    out, cum = [], 0.0
    for label, n in rows:
        share = int(n or 0) / total
        cum += share
        out.append({
            "label": str(label),
            "count": int(n or 0),
            "share": round(share, 4),
            "cumulative_share": round(cum, 4),
        })
    return out


def control_chart(db: Session, hours: int = 72, bucket: str = "hour") -> list[dict]:
    """p-chart: defect rate per bucket with 3-sigma control limits."""
    points = trend(db, hours, bucket)
    rates = [p["defect_rate"] for p in points if p["inspected"] > 0]
    if not rates:
        return []
    center = mean(rates)
    n_bar = mean([p["inspected"] for p in points if p["inspected"] > 0]) or 1.0
    sigma = (center * (1 - center) / n_bar) ** 0.5 if 0 < center < 1 else stdev(rates)
    ucl, lcl = center + 3 * sigma, max(center - 3 * sigma, 0.0)
    return [
        {
            "bucket": p["bucket"],
            "value": p["defect_rate"],
            "center": round(center, 5),
            "ucl": round(ucl, 5),
            "lcl": round(lcl, 5),
            "out_of_control": p["defect_rate"] > ucl or p["defect_rate"] < lcl,
        }
        for p in points
    ]


def confusion_matrix(db: Session, hours: int = 168) -> dict:
    """Live confusion matrix over parts whose metrology has come back."""
    since = _since(hours)
    row = db.execute(
        select(
            func.sum(case((
                (Inspection.predicted_defect == 0) & (Inspection.actual_defect == 0), 1), else_=0)),
            func.sum(case((
                (Inspection.predicted_defect == 1) & (Inspection.actual_defect == 0), 1), else_=0)),
            func.sum(case((
                (Inspection.predicted_defect == 0) & (Inspection.actual_defect == 1), 1), else_=0)),
            func.sum(case((
                (Inspection.predicted_defect == 1) & (Inspection.actual_defect == 1), 1), else_=0)),
        ).where(Inspection.inspected_at >= since, Inspection.actual_defect.isnot(None))
    ).one()
    tn, fp, fn, tp = (int(v or 0) for v in row)
    precision = safe_div(tp, tp + fp)
    recall = safe_div(tp, tp + fn)
    return {
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(safe_div(2 * precision * recall, precision + recall), 4),
        "accuracy": round(safe_div(tp + tn, tp + tn + fp + fn), 4),
        "evaluated": tp + tn + fp + fn,
    }


def cost_impact(db: Session, hours: int = 168, cost_fn: float = 10.0,
                cost_fp: float = 1.0) -> dict:
    cm = confusion_matrix(db, hours)
    tp, fp, fn, tn = cm["tp"], cm["fp"], cm["fn"], cm["tn"]
    positives = tp + fn
    n = tp + tn + fp + fn

    model_cost = fn * cost_fn + fp * cost_fp
    inspect_none = positives * cost_fn        # ship every defect
    inspect_all = (n - positives) * cost_fp   # re-inspect every good part

    savings = inspect_none - model_cost
    return {
        "window_hours": hours,
        "cost_false_negative": cost_fn,
        "cost_false_positive": cost_fp,
        "missed_defects": fn,
        "false_alarms": fp,
        "model_cost": round(model_cost, 2),
        "baseline_cost_inspect_none": round(inspect_none, 2),
        "baseline_cost_inspect_all": round(inspect_all, 2),
        "savings_vs_inspect_none": round(savings, 2),
        "savings_pct": round(100.0 * safe_div(savings, inspect_none), 2),
    }


def scoreboard(db: Session, hours: int = 24) -> dict:
    return {
        "kpis": kpis(db, hours),
        "by_machine": by_machine(db, hours),
        "by_shift": by_shift(db, hours),
        "by_product": by_product(db, hours),
        "risk_distribution": risk_distribution(db, hours),
        "defect_pareto": defect_pareto(db, hours),
        "trend": trend(db, hours),
    }


def machine_trend(db: Session, machine_id: str, hours: int = 24,
                  bucket: str = "hour") -> list[dict]:
    """Same shape as `trend`, scoped to one machine."""
    fmt = _BUCKETS.get(bucket, _BUCKETS["hour"])
    label = func.strftime(fmt, Inspection.inspected_at)
    rows = db.execute(
        select(
            label,
            func.count(Inspection.id),
            func.sum(Inspection.predicted_defect),
            func.avg(Inspection.defect_probability),
        )
        .where(Inspection.inspected_at >= _since(hours),
               Inspection.machine_id == machine_id)
        .group_by(label)
        .order_by(label)
    ).all()
    return [
        {
            "bucket": str(b),
            "inspected": int(n or 0),
            "defects": int(d or 0),
            "defect_rate": round(safe_div(int(d or 0), int(n or 0)), 5),
            "mean_risk": round(float(r or 0.0), 5),
        }
        for b, n, d, r in rows
    ]
