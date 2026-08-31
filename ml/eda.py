"""
QIS — exploratory data analysis.

Produces `data/eda_report.json`, which the FastAPI analytics endpoints serve to
the dashboard. Keeping EDA as a build artifact (rather than a notebook) means
the numbers on the dashboard are reproducible and versioned.

Usage
-----
    python ml/eda.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from domain import METROLOGY_COLUMNS, TARGET_COLUMN
from features import NUMERIC_RAW

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DATASET = DATA_DIR / "manufacturing_dataset.csv"
OUT = DATA_DIR / "eda_report.json"


def _num(x) -> float:
    """JSON-safe float."""
    v = float(x)
    return v if np.isfinite(v) else 0.0


def group_defect_rate(df: pd.DataFrame, col: str) -> list[dict]:
    g = df.groupby(col, observed=True)[TARGET_COLUMN].agg(["count", "sum", "mean"])
    g = g.sort_values("mean", ascending=False)
    return [
        {
            "key": str(k),
            "inspected": int(r["count"]),
            "defects": int(r["sum"]),
            "defect_rate": _num(r["mean"]),
        }
        for k, r in g.iterrows()
    ]


def main() -> None:
    if not DATASET.exists():
        raise SystemExit(
            f"{DATASET} not found — run `python ml/generate_dataset.py` first."
        )

    print("[QIS] loading dataset ...")
    df = pd.read_csv(DATASET, parse_dates=["timestamp"])
    n = len(df)
    y = df[TARGET_COLUMN]

    print("[QIS] computing summaries ...")

    # ---- class balance ---------------------------------------------------
    class_balance = {
        "total_records": int(n),
        "defects": int(y.sum()),
        "pass_count": int((y == 0).sum()),
        "defect_rate": _num(y.mean()),
        "imbalance_ratio": _num((y == 0).sum() / max(int(y.sum()), 1)),
    }

    # ---- numeric profile -------------------------------------------------
    numeric_profile = []
    for col in NUMERIC_RAW:
        s = pd.to_numeric(df[col], errors="coerce")
        good = s[y == 0]
        bad = s[y == 1]
        pooled = np.sqrt((good.var() + bad.var()) / 2.0)
        cohens_d = (bad.mean() - good.mean()) / pooled if pooled > 0 else 0.0
        numeric_profile.append({
            "feature": col,
            "mean": _num(s.mean()),
            "std": _num(s.std()),
            "min": _num(s.min()),
            "p25": _num(s.quantile(0.25)),
            "median": _num(s.median()),
            "p75": _num(s.quantile(0.75)),
            "max": _num(s.max()),
            "missing": int(s.isna().sum()),
            "mean_pass": _num(good.mean()),
            "mean_fail": _num(bad.mean()),
            "separation": _num(abs(cohens_d)),
        })
    numeric_profile.sort(key=lambda r: r["separation"], reverse=True)

    # ---- correlation with target ----------------------------------------
    corr = []
    for col in NUMERIC_RAW:
        s = pd.to_numeric(df[col], errors="coerce")
        if s.std() > 0:
            corr.append({"feature": col, "pearson_r": _num(np.corrcoef(s, y)[0, 1])})
    corr.sort(key=lambda r: abs(r["pearson_r"]), reverse=True)

    # ---- grouped defect rates -------------------------------------------
    by_machine = group_defect_rate(df, "machine_id")
    by_type = group_defect_rate(df, "machine_type")
    by_shift = group_defect_rate(df, "shift")
    by_product = group_defect_rate(df, "product_code")
    by_line = group_defect_rate(df, "line")

    # ---- defect taxonomy -------------------------------------------------
    dt = df.loc[y == 1, "defect_type"].value_counts()
    defect_types = [{"type": str(k), "count": int(v)} for k, v in dt.items()]
    sev = df.loc[y == 1, "defect_severity"].value_counts()
    severities = [{"severity": str(k), "count": int(v)} for k, v in sev.items()]

    # ---- daily trend -----------------------------------------------------
    daily = (
        df.set_index("timestamp")
        .resample("D")[TARGET_COLUMN]
        .agg(["count", "sum", "mean"])
        .reset_index()
    )
    trend = [
        {
            "date": r["timestamp"].strftime("%Y-%m-%d"),
            "inspected": int(r["count"]),
            "defects": int(r["sum"]),
            "defect_rate": _num(r["mean"]),
        }
        for _, r in daily.iterrows()
    ]

    # ---- tool-wear risk curve (the headline physical driver) -------------
    bins = pd.cut(df["tool_wear_min"], bins=20)
    wear = df.groupby(bins, observed=True)[TARGET_COLUMN].agg(["count", "mean"])
    wear_curve = [
        {
            "bin_center": _num((iv.left + iv.right) / 2),
            "inspected": int(r["count"]),
            "defect_rate": _num(r["mean"]),
        }
        for iv, r in wear.iterrows()
    ]

    report = {
        "generated_from": DATASET.name,
        "class_balance": class_balance,
        "numeric_profile": numeric_profile,
        "target_correlation": corr,
        "defect_rate_by_machine": by_machine,
        "defect_rate_by_machine_type": by_type,
        "defect_rate_by_shift": by_shift,
        "defect_rate_by_product": by_product,
        "defect_rate_by_line": by_line,
        "defect_types": defect_types,
        "defect_severities": severities,
        "daily_trend": trend,
        "tool_wear_risk_curve": wear_curve,
        "excluded_from_features": {
            "columns": METROLOGY_COLUMNS,
            "reason": "post-process metrology — known only after production, would leak the label",
        },
    }

    OUT.write_text(json.dumps(report, indent=2))
    print(f"[QIS] wrote {OUT.name}")
    print(f"[QIS] defect rate {class_balance['defect_rate']:.4f} "
          f"({class_balance['defects']:,} / {n:,})")
    print("[QIS] top target correlations:")
    for r in corr[:6]:
        print(f"        {r['feature']:<28} r={r['pearson_r']:+.4f}")


if __name__ == "__main__":
    main()
