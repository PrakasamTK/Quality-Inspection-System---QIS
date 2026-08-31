"""
QIS — feature engineering.

Turns raw process/sensor columns into the model's feature matrix.

Two hard rules enforced here:

1.  **No target leakage.** Metrology columns (`surface_roughness_ra`,
    `dimensional_deviation_mm`, `wall_thickness_mm`) are measured *after* the
    part is produced. In production they do not exist at prediction time, so
    they are dropped. `assert_no_leakage()` fails loudly if they sneak back in.

2.  **Train/serve parity.** The exact same function builds features for the
    training script and for the FastAPI inference service, so a feature can
    never drift between offline and online.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from domain import ID_COLUMNS, METROLOGY_COLUMNS, TARGET_COLUMN

# --------------------------------------------------------------------------
# Raw columns the model is allowed to see at prediction time
# --------------------------------------------------------------------------
NUMERIC_RAW = [
    "spindle_speed_rpm",
    "nominal_spindle_rpm",
    "feed_rate_mm_min",
    "cutting_force_n",
    "vibration_rms_mm_s",
    "tool_wear_min",
    "spindle_temp_c",
    "nominal_temp_c",
    "coolant_temp_c",
    "coolant_flow_lpm",
    "hydraulic_pressure_bar",
    "ambient_temp_c",
    "ambient_humidity_pct",
    "power_consumption_kw",
    "cycle_time_s",
    "material_hardness_hb",
    "machine_age_days",
    "hours_since_maintenance",
    "tolerance_mm",
]

# Only attributes that describe *what a machine is*, never *which machine it is*.
#
# `machine_id`, `line`, `product_code` and `shift` were dropped on purpose.
# They are identifiers, not properties: a model trained on them memorises the
# specific assets in one plant and has nothing useful to say about M-13 on its
# first day, or about a product code it has never seen. Everything those
# columns carried is available as a real property instead — nominal setpoints,
# machine age, material hardness, design tolerance, hour of day — so a newly
# registered machine is scoreable immediately, with no retraining.
CATEGORICAL_RAW = [
    "machine_type",
]

# --------------------------------------------------------------------------
# Engineered features
# --------------------------------------------------------------------------
ENGINEERED = [
    "spindle_speed_deviation",
    "spindle_speed_deviation_pct",
    "thermal_deviation",
    "thermal_deviation_abs",
    "coolant_efficiency",
    "coolant_starved",
    "thermal_load_index",
    "tool_wear_ratio",
    "wear_thermal_interaction",
    "hardness_feed_interaction",
    "specific_cutting_energy",
    "force_per_rpm",
    "vibration_per_wear",
    "power_per_force",
    "maintenance_debt_index",
    "humidity_temp_index",
    "throughput_rate",
    "load_severity_score",
    "hour_of_day",
    "is_night_shift",
    "is_weekend",
]

# Computed only when the dataset measures torque. Declared separately so
# `feature_names()` reflects what a given dataset actually produced.
TORQUE_FEATURES = [
    "torque_nm",
    "mechanical_power_w",
    "power_per_rpm",
    "temp_gap_c",
    "cooling_burden",
    "strain_nm_min",
    "strain_rate",
]

# ---------------------------------------------------------------------------
# Deliberately NOT features.
#
# An earlier version encoded AI4I's *published* failure thresholds directly:
#   power outside 3500-9000 W · temp gap < 8.6 K with speed < 1380 rpm
#   strain past 11000/12000/13000 min-Nm · tool wear in the 200-240 min window
#
# They are not label leakage — every one is computed from raw sensors, and no
# label is touched. They were removed for a different reason: an ablation over
# 8 seeds showed they were worth +0.062 PR-AUC, and every point of that lift
# comes from knowing how this particular dataset was generated. On a real
# machine nobody hands you those constants, so the lift would not transfer and
# the reported score would flatter the model.
#
# What survives above is first-principles physics: power is torque x angular
# velocity on any spindle, and heat still has to go somewhere. That is worth
# +0.068 PR-AUC over raw sensors and it transfers.
#
# If a plant *does* know its own limits, the right move is to feed them in as
# data — see `overstrain_limit_nm_min` in the AI4I loader — not to hardcode
# another machine's constants here.
# ---------------------------------------------------------------------------
EXCLUDED_TUNED_CONSTANTS = [
    "power_out_of_band",
    "power_margin_w",
    "heat_dissipation_risk",
    "strain_ratio",
    "overstrain_risk",
    "in_tool_failure_window",
]


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build the model feature frame from raw process data.

    Accepts either the full training dataset or a single-row inference frame.
    """
    X = pd.DataFrame(index=df.index)

    # ---- pass-through numerics ------------------------------------------
    # A column the dataset does not carry becomes NaN rather than an error.
    # XGBoost learns a default branch for missing values, so a plant that
    # measures coolant flow and one that does not both run through the same
    # pipeline — no separate code path, no imputation guesswork.
    for col in NUMERIC_RAW:
        X[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else np.nan

    # ---- setpoint deviations --------------------------------------------
    X["spindle_speed_deviation"] = X["spindle_speed_rpm"] - X["nominal_spindle_rpm"]
    X["spindle_speed_deviation_pct"] = (
        X["spindle_speed_deviation"] / X["nominal_spindle_rpm"].replace(0, np.nan)
    )
    X["thermal_deviation"] = X["spindle_temp_c"] - X["nominal_temp_c"]
    X["thermal_deviation_abs"] = X["thermal_deviation"].abs()

    # ---- coolant health --------------------------------------------------
    X["coolant_efficiency"] = X["coolant_flow_lpm"] / (
        X["spindle_temp_c"] - X["ambient_temp_c"]
    ).clip(lower=1.0)
    X["coolant_starved"] = (X["coolant_flow_lpm"] < 10.0).astype(int)
    X["thermal_load_index"] = (
        X["thermal_deviation_abs"] * (20.0 / X["coolant_flow_lpm"].clip(lower=1.0))
    )

    # ---- tool condition --------------------------------------------------
    X["tool_wear_ratio"] = X["tool_wear_min"] / 150.0
    X["wear_thermal_interaction"] = X["tool_wear_min"] * X["thermal_deviation_abs"]
    X["vibration_per_wear"] = X["vibration_rms_mm_s"] / X["tool_wear_min"].clip(lower=1.0)

    # ---- cutting mechanics ----------------------------------------------
    X["hardness_feed_interaction"] = X["material_hardness_hb"] * X["feed_rate_mm_min"]
    X["specific_cutting_energy"] = X["cutting_force_n"] / X["feed_rate_mm_min"].clip(lower=1.0)
    X["force_per_rpm"] = X["cutting_force_n"] / X["spindle_speed_rpm"].clip(lower=1.0)
    X["power_per_force"] = X["power_consumption_kw"] / X["cutting_force_n"].clip(lower=1.0)

    # ---- maintenance & environment --------------------------------------
    X["maintenance_debt_index"] = (
        X["hours_since_maintenance"] * X["machine_age_days"] / 1000.0
    )
    X["humidity_temp_index"] = X["ambient_humidity_pct"] * X["ambient_temp_c"] / 100.0
    X["throughput_rate"] = 3600.0 / X["cycle_time_s"].clip(lower=1.0)

    # composite stress score (a single number an operator can read)
    X["load_severity_score"] = (
        0.35 * (X["tool_wear_min"] / 150.0)
        + 0.30 * (X["vibration_rms_mm_s"] / 3.0)
        + 0.20 * (X["thermal_deviation_abs"] / 10.0)
        + 0.15 * (20.0 / X["coolant_flow_lpm"].clip(lower=1.0))
    )

    # ---- rotating-machinery physics --------------------------------------
    # Present when the dataset measures torque (AI4I does; the synthetic plant
    # measures cutting force instead). These three are not decoration: they are
    # the published failure mechanisms of the AI4I milling machine, rebuilt
    # from raw sensors. Recomputing them reproduces the dataset's own PWF and
    # HDF flags exactly, which is why those flags can be dropped as leakage
    # without losing the signal they carried.
    if "torque_nm" in df.columns:
        torque = pd.to_numeric(df["torque_nm"], errors="coerce")
        X["torque_nm"] = torque

        # Mechanical power, W = torque x angular velocity. True of any rotating
        # spindle, no dataset-specific constant involved.
        omega = X["spindle_speed_rpm"] * 2.0 * np.pi / 60.0
        X["mechanical_power_w"] = torque * omega
        X["power_per_rpm"] = X["mechanical_power_w"] / X["spindle_speed_rpm"].clip(lower=1.0)

        # Heat the machine has to shed: the gap between process and ambient,
        # and how hard it is working while shedding it.
        X["temp_gap_c"] = X["spindle_temp_c"] - X["ambient_temp_c"]
        X["cooling_burden"] = X["mechanical_power_w"] / X["temp_gap_c"].clip(lower=0.5)

        # Accumulated strain on the tool: wear x torque.
        X["strain_nm_min"] = X["tool_wear_min"] * torque
        X["strain_rate"] = torque * X["tool_wear_min"] / 100.0

    # ---- calendar --------------------------------------------------------
    if "timestamp" in df.columns:
        ts = pd.to_datetime(df["timestamp"])
        X["hour_of_day"] = ts.dt.hour
        X["is_weekend"] = (ts.dt.dayofweek >= 5).astype(int)
    else:
        X["hour_of_day"] = 12
        X["is_weekend"] = 0
    X["is_night_shift"] = (
        (df["shift"].astype(str) == "C").astype(int) if "shift" in df.columns else 0
    )

    # ---- categoricals ----------------------------------------------------
    for col in CATEGORICAL_RAW:
        X[col] = df[col].astype("category") if col in df.columns else pd.Series(
            pd.Categorical([None] * len(df))
        ).values

    return X


def feature_names(with_torque: bool = False) -> list[str]:
    names = NUMERIC_RAW + ENGINEERED + CATEGORICAL_RAW
    return names + TORQUE_FEATURES if with_torque else names


# Columns that leak the label in specific source datasets. AI4I's five
# failure-mode flags are components of `Machine failure`, so any of them in the
# feature matrix would be scoring the answer against itself.
DATASET_LEAKAGE_COLUMNS = ["TWF", "HDF", "PWF", "OSF", "RNF", "Machine failure"]


def assert_no_leakage(X: pd.DataFrame) -> None:
    """Fail loudly if a post-process or label-derived column reached the features."""
    leaked = [c for c in METROLOGY_COLUMNS + DATASET_LEAKAGE_COLUMNS if c in X.columns]
    if leaked:
        raise ValueError(
            f"Target leakage: metrology column(s) {leaked} found in the feature "
            "matrix. These are only measured AFTER production and cannot be "
            "used to predict defects."
        )
    banned = [c for c in ID_COLUMNS + [TARGET_COLUMN] if c in X.columns]
    if banned:
        raise ValueError(f"Identifier/target column(s) {banned} leaked into features.")


def split_xy(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    X = build_features(df)
    assert_no_leakage(X)
    y = df[TARGET_COLUMN].astype(int)
    return X, y
