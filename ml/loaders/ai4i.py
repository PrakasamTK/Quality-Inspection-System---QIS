"""
QIS — loader for the AI4I 2020 Predictive Maintenance dataset (UCI).

Source
------
S. Matzka, "Explainable Artificial Intelligence for Predictive Maintenance
Applications", 2020 Third International Conference on Artificial Intelligence
for Industries. UCI ML Repository, dataset 601.
10,000 rows · 14 columns · 339 failures (3.39%).

What this file does
-------------------
Maps the AI4I column names onto the QIS canonical schema so that the same
feature pipeline, API and dashboard run unchanged on it. Only this loader is
dataset-specific — that is the whole point of keeping it in its own module.

Leakage
-------
AI4I ships five failure-mode flags: TWF, HDF, PWF, OSF, RNF. `Machine failure`
is (very nearly) their logical OR, so any of them in the feature matrix is
straight label leakage — HDF alone correlates +0.58 with the target. They are
dropped here and listed in LEAKAGE_COLUMNS so `assert_no_leakage` can enforce
it downstream.

Crucially, dropping them costs nothing. The published failure mechanisms are
defined in terms of the raw sensors, and recomputing them from those sensors
reproduces the flags exactly:

    power  = torque x angular velocity, failure outside 3500-9000 W
             -> 95 rows, and PWF has exactly 95
    heat   = (process temp - air temp) < 8.6 K and speed < 1380 rpm
             -> 115 rows, and HDF has exactly 115

So the physics is recoverable from legitimate inputs. That is feature
engineering; using the flags themselves would be cheating.

Known label noise
-----------------
9 rows have `Machine failure = 1` with no mode flagged, and 18 have a mode
flagged with `Machine failure = 0`. This is documented in the dataset and left
untouched: silently "repairing" labels to flatter a score is not something you
can defend later. It puts a small ceiling on achievable accuracy.

Caveats worth stating out loud
------------------------------
* **One machine.** AI4I records a single milling machine. There is no
  `machine_id`, so the fleet view will show exactly one asset. Inventing a
  fleet by splitting rows at random would be fabrication.
* **No timestamps.** `UDI` is the production sequence, so timestamps are
  synthesised by spacing rows at a fixed cycle time. That is a presentation
  device for the trend and SPC charts, not data — and it is not a feature.
* **`Machine failure` is not `part defective`.** It means the machine failed
  during that cycle. QIS treats it as the quality event, which is the
  predictive-maintenance framing of the same problem.

Usage
-----
    python ml/loaders/ai4i.py --input path/to/ai4i2020.csv
    # -> data/ai4i_canonical.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
OUT = DATA_DIR / "ai4i_canonical.csv"

DATASET_NAME = "AI4I 2020 Predictive Maintenance (UCI 601)"

# Never features — these are components of the target.
LEAKAGE_COLUMNS = ["TWF", "HDF", "PWF", "OSF", "RNF"]

# Documented overstrain limits per product quality variant, in min·Nm.
OVERSTRAIN_LIMIT = {"L": 11_000.0, "M": 12_000.0, "H": 13_000.0}

# Product quality variants, promoted to QIS product master data.
VARIANTS = {
    "L": ("VAR-L", "Low quality variant"),
    "M": ("VAR-M", "Medium quality variant"),
    "H": ("VAR-H", "High quality variant"),
}

MACHINE_ID = "MILL-01"
MACHINE_TYPE = "CNC_MILL"
LINE = "LINE-A"

CYCLE_SECONDS = 60.0  # spacing used to synthesise the production timeline
START = pd.Timestamp("2026-05-01 06:00:00")


def _clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Strip the UTF-8 BOM and surrounding whitespace from header names."""
    df.columns = [c.replace("\ufeff", "").strip() for c in df.columns]
    return df


def load_raw(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = _clean_columns(df)

    required = [
        "UDI", "Product ID", "Type", "Air temperature [K]",
        "Process temperature [K]", "Rotational speed [rpm]",
        "Torque [Nm]", "Tool wear [min]", "Machine failure",
    ]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise SystemExit(
            f"{path.name} is missing expected AI4I columns: {missing}\n"
            f"Found: {list(df.columns)}"
        )
    return df


def to_canonical(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.sort_values("UDI").reset_index(drop=True)
    n = len(df)

    variant = df["Type"].astype(str).str.upper()
    product_code = variant.map(lambda v: VARIANTS.get(v, ("VAR-?", ""))[0])

    # --- unit conversion: the dataset is in kelvin ------------------------
    air_c = df["Air temperature [K]"] - 273.15
    process_c = df["Process temperature [K]"] - 273.15

    rpm = df["Rotational speed [rpm]"].astype(float)
    torque = df["Torque [Nm]"].astype(float)
    wear = df["Tool wear [min]"].astype(float)

    # --- synthesised production timeline (presentation only) --------------
    timestamp = START + pd.to_timedelta(np.arange(n) * CYCLE_SECONDS, unit="s")
    hour = timestamp.hour
    shift = np.where((hour >= 6) & (hour < 14), "A",
                     np.where((hour >= 14) & (hour < 22), "B", "C"))
    batch_id = [f"B-{MACHINE_ID.split('-')[1]}-{i // 240:05d}" for i in range(n)]

    # --- setpoints: AI4I has none, so use the process median --------------
    nominal_rpm = float(rpm.median())
    nominal_temp = float(process_c.median())

    # --- defect taxonomy for the dashboard (NOT a feature) ----------------
    defect_type = np.full(n, "NONE", dtype=object)
    for flag, label in [("TWF", "TOOL_WEAR"), ("HDF", "HEAT_DISSIPATION"),
                        ("PWF", "POWER"), ("OSF", "OVERSTRAIN"), ("RNF", "RANDOM")]:
        if flag in df.columns:
            defect_type = np.where((df[flag] == 1) & (defect_type == "NONE"),
                                   label, defect_type)
    failed = df["Machine failure"] == 1
    defect_type = np.where(failed & (defect_type == "NONE"), "UNCLASSIFIED",
                           np.where(failed, defect_type, "NONE"))

    out = pd.DataFrame({
        "record_id": [f"AI4I-{int(u):06d}" for u in df["UDI"]],
        "timestamp": timestamp,
        "machine_id": MACHINE_ID,
        "machine_type": MACHINE_TYPE,
        "line": LINE,
        "batch_id": batch_id,
        "product_code": product_code,
        "part_id": df["Product ID"].astype(str),
        "operator_id": "OP-UNKNOWN",
        "shift": shift,

        # --- process / sensor features ---
        "spindle_speed_rpm": rpm,
        "nominal_spindle_rpm": nominal_rpm,
        "torque_nm": torque,
        "tool_wear_min": wear,
        "spindle_temp_c": process_c.round(2),
        "nominal_temp_c": round(nominal_temp, 2),
        "ambient_temp_c": air_c.round(2),
        "overstrain_limit_nm_min": variant.map(OVERSTRAIN_LIMIT).astype(float),

        # --- labels ---
        "defect_type": defect_type,
        "defect_severity": np.where(failed, "MAJOR", "NONE"),
        "inspection_result": np.where(failed, "FAIL", "PASS"),
        "is_defective": df["Machine failure"].astype(int),
    })
    return out


def summarise(df: pd.DataFrame, raw: pd.DataFrame) -> None:
    modes = [c for c in LEAKAGE_COLUMNS if c in raw.columns]
    any_mode = raw[modes].sum(axis=1) > 0 if modes else pd.Series(False, index=raw.index)
    target = raw["Machine failure"]

    print(f"[AI4I] source        : {DATASET_NAME}")
    print(f"[AI4I] rows          : {len(df):,}")
    print(f"[AI4I] failures      : {int(target.sum())}  ({target.mean():.4%})")
    print(f"[AI4I] dropped (leak): {', '.join(modes)}")
    print(f"[AI4I] label noise   : {int(((target == 1) & ~any_mode).sum())} failures with no mode, "
          f"{int(((target == 0) & any_mode).sum())} modes with no failure  (left as-is)")
    print(f"[AI4I] machines      : 1 ({MACHINE_ID}) — AI4I records a single milling machine")
    print(f"[AI4I] products      : {df['product_code'].nunique()} quality variants")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert AI4I 2020 into the QIS schema")
    ap.add_argument("--input", required=True, type=Path, help="path to ai4i2020.csv")
    ap.add_argument("--output", type=Path, default=OUT)
    args = ap.parse_args()

    if not args.input.exists():
        raise SystemExit(f"{args.input} not found.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw = load_raw(args.input)
    canonical = to_canonical(raw)
    canonical.to_csv(args.output, index=False)

    summarise(canonical, raw)
    print(f"[AI4I] wrote {args.output.relative_to(ROOT)}  "
          f"({args.output.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
