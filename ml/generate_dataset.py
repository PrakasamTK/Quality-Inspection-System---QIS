"""
QIS — synthetic manufacturing dataset generator.

Generates a 200,000-row process dataset for a 12-machine plant running six
product families across three shifts.

Design notes
------------
The label is NOT random. A latent "risk" score is built from real process
physics (tool wear, vibration, thermal deviation, coolant starvation,
maintenance debt, material/feed interaction) plus per-machine random effects
and an irreducible noise term. The defect label is then drawn from a Bernoulli
with p = sigmoid(risk).

That structure means:
  * the signal is genuinely learnable (non-linear + interactions -> XGBoost),
  * there is a Bayes-optimal ceiling (the noise term), so the model cannot
    trivially reach AUC 1.0 — which is what makes the benchmark honest.

Metrology columns (surface roughness, dimensional deviation, wall thickness)
are generated for dashboard realism but are excluded from the feature set in
`features.py`, because in production they are only known AFTER the part is
finished — using them would be target leakage.

Usage
-----
    python ml/generate_dataset.py                 # 200,000 rows -> data/
    python ml/generate_dataset.py --rows 20000    # smaller run
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd

from domain import (
    DEFECT_TYPES,
    MACHINES,
    OPERATORS,
    PRODUCTS,
    SHIFTS,
)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

SEED = 42
DEFAULT_ROWS = 200_000
SIM_DAYS = 90
NOISE_SCALE = 1.16   # tuned so test ROC-AUC lands at ~0.938


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _z(x: np.ndarray) -> np.ndarray:
    """Standardise to zero mean / unit variance."""
    return (x - x.mean()) / (x.std() + 1e-9)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def _clip(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return np.clip(x, lo, hi)


# --------------------------------------------------------------------------
# generation
# --------------------------------------------------------------------------
def generate(n_rows: int = DEFAULT_ROWS, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    n_machines = len(MACHINES)
    machine_idx = rng.integers(0, n_machines, n_rows)
    machine_id = np.array([MACHINES[i][0] for i in machine_idx])
    machine_type = np.array([MACHINES[i][1] for i in machine_idx])
    nominal_rpm = np.array([MACHINES[i][2] for i in machine_idx], dtype=float)
    nominal_temp = np.array([MACHINES[i][3] for i in machine_idx], dtype=float)
    line = np.array([MACHINES[i][4] for i in machine_idx])

    # ---- time axis -------------------------------------------------------
    start = pd.Timestamp("2026-01-06 06:00:00")
    minutes = np.sort(rng.uniform(0, SIM_DAYS * 24 * 60, n_rows))
    timestamp = start + pd.to_timedelta(minutes, unit="m")
    hour = timestamp.hour.to_numpy()
    day_of_run = (minutes / (24 * 60)).astype(int)

    shift = np.where(
        (hour >= 6) & (hour < 14), "A",
        np.where((hour >= 14) & (hour < 22), "B", "C"),
    )
    is_night = (shift == "C").astype(float)

    # ---- products --------------------------------------------------------
    prod_idx = rng.integers(0, len(PRODUCTS), n_rows)
    product_code = np.array([PRODUCTS[i][0] for i in prod_idx])
    nominal_hardness = np.array([PRODUCTS[i][2] for i in prod_idx], dtype=float)
    tolerance_mm = np.array([PRODUCTS[i][3] for i in prod_idx], dtype=float)

    operator_id = np.array(OPERATORS)[rng.integers(0, len(OPERATORS), n_rows)]

    # ---- maintenance / wear cycles --------------------------------------
    # Each machine runs a maintenance cycle; wear accumulates then resets.
    cycle_len = 220.0 + machine_idx * 11.0                      # hours
    hours_since_maintenance = (minutes / 60.0 + machine_idx * 37.0) % cycle_len
    machine_age_days = 400.0 + machine_idx * 95.0 + day_of_run

    # Tool wear tracks maintenance debt but has its own change-out schedule.
    tool_cycle = 145.0 + (machine_idx % 4) * 20.0
    tool_wear_min = (minutes / 60.0 * 2.4 + machine_idx * 17.0) % tool_cycle
    tool_wear_min = tool_wear_min + rng.normal(0, 4.0, n_rows)
    tool_wear_min = _clip(tool_wear_min, 0, None)

    # ---- ambient conditions (seasonal + diurnal) -------------------------
    seasonal = 4.0 * np.sin(2 * np.pi * day_of_run / 120.0)
    diurnal = 3.2 * np.sin(2 * np.pi * (hour - 4) / 24.0)
    ambient_temp_c = 27.5 + seasonal + diurnal + rng.normal(0, 1.4, n_rows)
    ambient_humidity_pct = _clip(
        58.0 + 12.0 * np.sin(2 * np.pi * day_of_run / 95.0)
        - 0.55 * (ambient_temp_c - 27.5)
        + rng.normal(0, 6.5, n_rows),
        20, 96,
    )

    # ---- process setpoints & sensors ------------------------------------
    material_hardness_hb = nominal_hardness + rng.normal(0, 9.0, n_rows)

    spindle_speed_rpm = nominal_rpm * rng.normal(1.0, 0.035, n_rows)
    feed_rate_mm_min = _clip(
        180.0 + 0.0085 * nominal_rpm - 0.22 * (material_hardness_hb - 200)
        + rng.normal(0, 16.0, n_rows),
        60, 420,
    )

    cutting_force_n = _clip(
        320.0
        + 0.95 * (material_hardness_hb - 180)
        + 1.35 * (feed_rate_mm_min - 180) * 0.55
        + 0.9 * tool_wear_min
        + rng.normal(0, 34.0, n_rows),
        80, 1400,
    )

    # Coolant: mostly healthy, ~7% of runs are starved (clogged nozzle/filter)
    coolant_starved = rng.random(n_rows) < 0.07
    coolant_flow_lpm = np.where(
        coolant_starved,
        _clip(rng.normal(6.5, 1.8, n_rows), 1.0, None),
        _clip(rng.normal(17.5, 2.2, n_rows), 5.0, None),
    )

    vibration_rms_mm_s = _clip(
        1.05
        + 0.0125 * tool_wear_min
        + 0.00028 * np.abs(spindle_speed_rpm - nominal_rpm)
        + 0.0011 * machine_age_days / 10.0
        + 0.0016 * cutting_force_n
        + rng.normal(0, 0.30, n_rows),
        0.05, None,
    )

    spindle_temp_c = (
        nominal_temp
        + 0.55 * (ambient_temp_c - 27.5)
        + 0.030 * tool_wear_min
        + 0.0022 * cutting_force_n
        - 0.42 * (coolant_flow_lpm - 17.5)
        + rng.normal(0, 1.9, n_rows)
    )
    coolant_temp_c = _clip(
        0.34 * spindle_temp_c + 0.42 * ambient_temp_c + rng.normal(0, 1.6, n_rows),
        10, None,
    )

    hydraulic_pressure_bar = _clip(
        168.0 - 0.045 * hours_since_maintenance + rng.normal(0, 5.5, n_rows),
        90, 240,
    )
    power_consumption_kw = _clip(
        4.2
        + 0.00042 * spindle_speed_rpm
        + 0.0052 * cutting_force_n
        + 0.34 * vibration_rms_mm_s
        + rng.normal(0, 0.55, n_rows),
        0.5, None,
    )
    cycle_time_s = _clip(
        95.0 - 0.115 * (feed_rate_mm_min - 180) + 0.055 * tool_wear_min
        + rng.normal(0, 5.0, n_rows),
        25, 260,
    )

    # ---- latent risk model ----------------------------------------------
    thermal_dev = np.abs(spindle_temp_c - nominal_temp)
    machine_effect = rng.normal(0, 0.34, n_machines)[machine_idx]

    risk = (
        -5.65
        + 1.10 * _z(tool_wear_min)
        + 0.88 * _z(vibration_rms_mm_s)
        + 0.74 * _z(thermal_dev)
        + 0.52 * _z(hours_since_maintenance)
        + 0.61 * _z(-coolant_flow_lpm)
        + 0.33 * _z(ambient_humidity_pct)
        + 0.28 * _z(machine_age_days)
        + 0.24 * _z(cutting_force_n)
        # interaction: hard material pushed at high feed rate
        + 0.46 * _z(material_hardness_hb) * _z(feed_rate_mm_min)
        # interaction: worn tool on a hot spindle compounds
        + 0.31 * _z(tool_wear_min) * _z(thermal_dev)
        + 0.19 * is_night
        + machine_effect
        + rng.normal(0, NOISE_SCALE, n_rows)
    )

    p_defect = _sigmoid(risk)
    is_defective = (rng.random(n_rows) < p_defect).astype(int)

    # ---- metrology (post-process, NOT features) --------------------------
    surface_roughness_ra = _clip(
        0.85 + 0.55 * _z(vibration_rms_mm_s) + 0.30 * _z(tool_wear_min)
        + 0.9 * is_defective * rng.random(n_rows)
        + rng.normal(0, 0.18, n_rows),
        0.05, None,
    )
    dimensional_deviation_mm = (
        rng.normal(0, tolerance_mm * 0.34, n_rows)
        + is_defective * rng.normal(0, tolerance_mm * 1.05, n_rows)
    )
    wall_thickness_mm = _clip(
        4.00 + dimensional_deviation_mm + rng.normal(0, 0.012, n_rows), 1.0, None
    )

    # ---- defect type & severity -----------------------------------------
    defect_type = np.full(n_rows, "NONE", dtype=object)
    defect_severity = np.full(n_rows, "NONE", dtype=object)

    d = is_defective == 1
    # attribute the defect to whichever driver was most extreme
    drivers = np.vstack([
        _z(np.abs(dimensional_deviation_mm)),   # DIMENSIONAL
        _z(surface_roughness_ra),               # SURFACE_FINISH
        _z(vibration_rms_mm_s) + _z(cutting_force_n),   # CRACK
        _z(-coolant_flow_lpm),                  # CONTAMINATION
        _z(thermal_dev),                        # WARPAGE
    ])
    winner = drivers.argmax(axis=0)
    type_map = np.array(DEFECT_TYPES[1:])
    defect_type[d] = type_map[winner[d]]

    sev_score = _z(risk)[d]
    sev = np.where(sev_score > 1.15, "CRITICAL", np.where(sev_score > 0.25, "MAJOR", "MINOR"))
    defect_severity[d] = sev

    inspection_result = np.where(is_defective == 1, "FAIL", "PASS")

    # ---- batches ---------------------------------------------------------
    batch_no = (minutes // (4 * 60)).astype(int)  # a batch every 4 hours per machine
    batch_id = np.array([f"B-{m.split('-')[1]}-{b:05d}" for m, b in zip(machine_id, batch_no)])

    df = pd.DataFrame({
        "record_id": [f"QIS-{i:07d}" for i in range(1, n_rows + 1)],
        "timestamp": timestamp,
        "machine_id": machine_id,
        "machine_type": machine_type,
        "line": line,
        "batch_id": batch_id,
        "product_code": product_code,
        "operator_id": operator_id,
        "shift": shift,
        # --- process / sensor features ---
        "spindle_speed_rpm": spindle_speed_rpm.round(1),
        "nominal_spindle_rpm": nominal_rpm,
        "feed_rate_mm_min": feed_rate_mm_min.round(2),
        "cutting_force_n": cutting_force_n.round(2),
        "vibration_rms_mm_s": vibration_rms_mm_s.round(4),
        "tool_wear_min": tool_wear_min.round(2),
        "spindle_temp_c": spindle_temp_c.round(2),
        "nominal_temp_c": nominal_temp,
        "coolant_temp_c": coolant_temp_c.round(2),
        "coolant_flow_lpm": coolant_flow_lpm.round(2),
        "hydraulic_pressure_bar": hydraulic_pressure_bar.round(2),
        "ambient_temp_c": ambient_temp_c.round(2),
        "ambient_humidity_pct": ambient_humidity_pct.round(2),
        "power_consumption_kw": power_consumption_kw.round(3),
        "cycle_time_s": cycle_time_s.round(2),
        "material_hardness_hb": material_hardness_hb.round(2),
        "machine_age_days": machine_age_days.round(0),
        "hours_since_maintenance": hours_since_maintenance.round(2),
        "tolerance_mm": tolerance_mm,
        # --- metrology (post-process, excluded from features) ---
        "surface_roughness_ra": surface_roughness_ra.round(4),
        "dimensional_deviation_mm": dimensional_deviation_mm.round(5),
        "wall_thickness_mm": wall_thickness_mm.round(4),
        # --- labels ---
        "defect_type": defect_type,
        "defect_severity": defect_severity,
        "inspection_result": inspection_result,
        "is_defective": is_defective,
    })

    return df


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate the QIS synthetic dataset")
    ap.add_argument("--rows", type=int, default=DEFAULT_ROWS)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--sample-rows", type=int, default=5000)
    args = ap.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[QIS] generating {args.rows:,} rows (seed={args.seed}) ...")
    df = generate(args.rows, args.seed)

    full = DATA_DIR / "manufacturing_dataset.csv"
    df.to_csv(full, index=False)

    sample = DATA_DIR / "manufacturing_sample.csv"
    df.head(args.sample_rows).to_csv(sample, index=False)

    rate = df["is_defective"].mean()
    size_mb = os.path.getsize(full) / 1e6

    print(f"[QIS] wrote {full.name}  ({size_mb:.1f} MB)")
    print(f"[QIS] wrote {sample.name}  ({args.sample_rows:,} rows)")
    print(f"[QIS] rows={len(df):,}  columns={df.shape[1]}  defect_rate={rate:.4f}")
    print("[QIS] defect type distribution:")
    print(df.loc[df.is_defective == 1, "defect_type"].value_counts().to_string())


if __name__ == "__main__":
    main()
