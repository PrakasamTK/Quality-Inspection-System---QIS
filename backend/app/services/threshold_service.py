"""Interactive threshold / cost simulation.

Lets a quality engineer answer "what happens to our scrap and re-inspection
load if we move the action limit?" without retraining anything.
"""

from __future__ import annotations

from app.core.exceptions import ValidationError
from app.services.inference_service import get_inference_service
from app.services.model_service import threshold_sweep


def simulate(threshold: float, cost_fn: float = 10.0, cost_fp: float = 1.0) -> dict:
    if not 0.0 < threshold < 1.0:
        raise ValidationError("threshold must be between 0 and 1 (exclusive).")

    sweep = threshold_sweep()
    if not sweep:
        raise ValidationError("No threshold sweep available — retrain the model.")

    row = min(sweep, key=lambda r: abs(r["threshold"] - threshold))
    current = get_inference_service().threshold
    return {
        "threshold": round(row["threshold"], 4),
        "cost_false_negative": cost_fn,
        "cost_false_positive": cost_fp,
        "precision": round(row["precision"], 4),
        "recall": round(row["recall"], 4),
        "f1": round(row["f1"], 4),
        "expected_cost": round(row["fn"] * cost_fn + row["fp"] * cost_fp, 2),
        "missed_defects": row["fn"],
        "false_alarms": row["fp"],
        "is_current": abs(row["threshold"] - current) < 1e-6,
    }


def sweep(cost_fn: float = 10.0, cost_fp: float = 1.0) -> list[dict]:
    current = get_inference_service().threshold
    out = []
    for r in threshold_sweep():
        out.append({
            "threshold": round(r["threshold"], 4),
            "cost_false_negative": cost_fn,
            "cost_false_positive": cost_fp,
            "precision": round(r["precision"], 4),
            "recall": round(r["recall"], 4),
            "f1": round(r["f1"], 4),
            "expected_cost": round(r["fn"] * cost_fn + r["fp"] * cost_fp, 2),
            "missed_defects": r["fn"],
            "false_alarms": r["fp"],
            "is_current": abs(r["threshold"] - current) < 1e-6,
        })
    return out


def optimal(cost_fn: float = 10.0, cost_fp: float = 1.0) -> dict:
    rows = sweep(cost_fn, cost_fp)
    if not rows:
        raise ValidationError("No threshold sweep available.")
    return min(rows, key=lambda r: r["expected_cost"])


def apply_threshold(value: float) -> dict:
    """Override the live decision threshold (in-memory, resets on restart)."""
    if not 0.0 < value < 1.0:
        raise ValidationError("threshold must be between 0 and 1 (exclusive).")
    svc = get_inference_service()
    previous = svc.threshold
    svc.threshold = float(value)
    return {"previous_threshold": previous, "threshold": svc.threshold}
