"""
QIS — inference service.

Responsibilities
----------------
* Load the XGBoost booster **once** at application startup, not per request.
* Rebuild features with the *same* code used in training (`app.ml`), so
  train/serve parity is structural rather than a convention someone remembers.
* Apply the frozen decision threshold that was tuned on validation data.
* Produce per-prediction SHAP contributions so the dashboard can explain
  *why* a part was flagged — an inspector will not act on a bare number.
* Track latency so `/model/health` reports real p50/p95 rather than a guess.

SHAP without the `shap` package
-------------------------------
XGBoost computes exact TreeSHAP internally. Passing `pred_contribs=True`
returns one contribution per feature plus a bias term, in log-odds space. That
avoids an extra heavyweight dependency and is faster than the generic explainer.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb

from app.core.config import settings
from app.core.constants import risk_band
from app.core.exceptions import ArtifactMissingError, ModelNotLoadedError
from app.core.logging import get_logger
from app.ml import build_features

log = get_logger(__name__)

# Friendly labels so the UI never shows a raw snake_case feature name.
FEATURE_LABELS: dict[str, str] = {
    "load_severity_score": "Composite process stress",
    "coolant_starved": "Coolant starvation",
    "tool_wear_ratio": "Tool wear (vs. change interval)",
    "tool_wear_min": "Tool wear (minutes)",
    "wear_thermal_interaction": "Worn tool running hot",
    "thermal_load_index": "Thermal load vs. coolant",
    "thermal_deviation_abs": "Spindle temperature deviation",
    "thermal_deviation": "Spindle temperature deviation",
    "vibration_rms_mm_s": "Spindle vibration",
    "vibration_per_wear": "Vibration per unit wear",
    "coolant_flow_lpm": "Coolant flow rate",
    "coolant_efficiency": "Coolant efficiency",
    "coolant_temp_c": "Coolant temperature",
    "spindle_temp_c": "Spindle temperature",
    "cutting_force_n": "Cutting force",
    "specific_cutting_energy": "Specific cutting energy",
    "force_per_rpm": "Cutting force per RPM",
    "hardness_feed_interaction": "Hard material at high feed",
    "material_hardness_hb": "Material hardness",
    "feed_rate_mm_min": "Feed rate",
    "spindle_speed_rpm": "Spindle speed",
    "spindle_speed_deviation": "Spindle speed deviation",
    "spindle_speed_deviation_pct": "Spindle speed deviation (%)",
    "maintenance_debt_index": "Maintenance debt",
    "hours_since_maintenance": "Hours since maintenance",
    "machine_age_days": "Machine age",
    "hydraulic_pressure_bar": "Hydraulic pressure",
    "power_consumption_kw": "Power draw",
    "power_per_force": "Power per unit force",
    "ambient_humidity_pct": "Ambient humidity",
    "ambient_temp_c": "Ambient temperature",
    "humidity_temp_index": "Humidity/temperature index",
    "cycle_time_s": "Cycle time",
    "throughput_rate": "Throughput rate",
    "is_night_shift": "Night shift",
    "hour_of_day": "Hour of day",
    "is_weekend": "Weekend run",
    "machine_id": "Machine",
    "machine_type": "Machine type",
    "line": "Production line",
    "product_code": "Product",
    "shift": "Shift",
    "tolerance_mm": "Design tolerance",
    "nominal_spindle_rpm": "Nominal spindle speed",
    "nominal_temp_c": "Nominal temperature",
}

# Concrete corrective actions keyed by the dominant risk driver.
ACTIONS: dict[str, str] = {
    "coolant_starved": "Check the coolant nozzle and filter — flow is below spec.",
    "coolant_flow_lpm": "Restore coolant flow to 15-20 L/min before the next cycle.",
    "coolant_efficiency": "Coolant is not removing heat effectively; inspect the delivery line.",
    "tool_wear_ratio": "Schedule a tool change — the insert is near end of life.",
    "tool_wear_min": "Schedule a tool change — the insert is near end of life.",
    "wear_thermal_interaction": "Change the tool and let the spindle cool before resuming.",
    "thermal_load_index": "Reduce spindle load or increase coolant flow.",
    "thermal_deviation_abs": "Spindle is off its thermal setpoint — allow it to stabilise.",
    "vibration_rms_mm_s": "Check tool holder balance and workpiece clamping.",
    "hardness_feed_interaction": "Reduce feed rate for this material hardness.",
    "cutting_force_n": "Cutting force is high — reduce depth of cut or feed.",
    "maintenance_debt_index": "Machine is overdue for preventive maintenance.",
    "hours_since_maintenance": "Machine is overdue for preventive maintenance.",
    "load_severity_score": "Overall process stress is high — review setup before continuing.",
}


class InferenceService:
    """Thread-safe singleton wrapper around the trained booster."""

    _instance: "InferenceService | None" = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self.booster: xgb.Booster | None = None
        self.meta: dict[str, Any] = {}
        self.metrics: dict[str, Any] = {}
        self.importance: list[dict] = []
        self.feature_names: list[str] = []
        self.categories: dict[str, list[str]] = {}
        self.threshold: float = 0.5
        self.model_version: str = "unloaded"
        self.loaded_at: datetime | None = None
        self._latencies: deque[float] = deque(maxlen=2000)
        self._calls: int = 0

    # -- singleton ---------------------------------------------------------
    @classmethod
    def instance(cls) -> "InferenceService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    # -- lifecycle ---------------------------------------------------------
    def load(self) -> None:
        model_path: Path = settings.model_path
        meta_path: Path = settings.model_meta_path

        if not model_path.exists() or not meta_path.exists():
            raise ArtifactMissingError(
                "Model artifacts not found. Run `python ml/generate_dataset.py` "
                "then `python ml/train.py` before starting the API.",
                {"expected": str(model_path)},
            )

        self.meta = json.loads(meta_path.read_text())
        self.feature_names = self.meta["feature_names"]
        self.categories = self.meta.get("categories", {})
        self.threshold = float(self.meta.get("decision_threshold", 0.5))
        self.model_version = self.meta.get("model_version", "1.0.0")

        booster = xgb.Booster()
        booster.load_model(str(model_path))
        self.booster = booster

        if settings.metrics_path.exists():
            self.metrics = json.loads(settings.metrics_path.read_text())
        if settings.importance_path.exists():
            self.importance = json.loads(settings.importance_path.read_text())

        self.loaded_at = datetime.now(timezone.utc)
        log.info(
            "Model v%s loaded — %d features, threshold %.3f, ROC-AUC %.4f",
            self.model_version,
            len(self.feature_names),
            self.threshold,
            self.metrics.get("headline", {}).get("roc_auc", 0.0),
        )

    @property
    def is_loaded(self) -> bool:
        return self.booster is not None

    def _require(self) -> xgb.Booster:
        if self.booster is None:
            raise ModelNotLoadedError("The model is not loaded yet.")
        return self.booster

    # -- feature prep ------------------------------------------------------
    def prepare(self, rows: list[dict]) -> pd.DataFrame:
        """Raw snapshots -> the exact feature matrix the model was trained on.

        Machine and product attributes the caller omitted are resolved from the
        asset registry (i.e. the database). A caller who supplies them inline
        can score a machine that is not registered at all, which is what makes
        this usable against a fleet the model has never seen.
        """
        from app.services.registry_service import get_registry

        registry = get_registry()
        resolved = [registry.resolve(r) for r in rows]
        df = pd.DataFrame(resolved)

        if "timestamp" not in df.columns:
            df["timestamp"] = pd.Timestamp.utcnow()
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
        df["timestamp"] = df["timestamp"].fillna(pd.Timestamp.utcnow())
        if "shift" not in df.columns:
            df["shift"] = "A"

        X = build_features(df)

        # Freeze categorical levels to the training vocabulary. A machine_type
        # the model never saw becomes NaN rather than an error — XGBoost routes
        # missing categories down its default branch, so an unfamiliar asset
        # class degrades gracefully instead of failing the request.
        for col, levels in self.categories.items():
            if col in X.columns:
                X[col] = pd.Categorical(X[col].astype(str), categories=levels)

        for col in self.feature_names:
            if col not in X.columns:
                X[col] = np.nan
        return X[self.feature_names]

    # -- prediction --------------------------------------------------------
    def predict(self, rows: list[dict], with_factors: bool = True) -> list[dict]:
        booster = self._require()
        t0 = time.perf_counter()

        X = self.prepare(rows)
        dm = xgb.DMatrix(X, enable_categorical=True, feature_names=self.feature_names)
        probs = booster.predict(dm)

        contribs = None
        if with_factors:
            contribs = booster.predict(dm, pred_contribs=True)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        per_row = elapsed_ms / max(len(rows), 1)
        self._latencies.append(per_row)
        self._calls += len(rows)

        out: list[dict] = []
        for i, row in enumerate(rows):
            p = float(probs[i])
            predicted = int(p >= self.threshold)
            factors = (
                self._top_factors(contribs[i], X.iloc[i]) if contribs is not None else []
            )
            out.append({
                "defect_probability": round(p, 6),
                "predicted_defect": bool(predicted),
                "verdict": "FAIL" if predicted else "PASS",
                "risk_band": risk_band(p).value,
                "threshold_used": round(self.threshold, 4),
                "confidence": round(min(abs(p - self.threshold) / max(self.threshold, 1e-6), 1.0), 4),
                "model_version": self.model_version,
                "inference_ms": round(per_row, 3),
                "top_factors": factors,
                "recommendation": self._recommend(p, predicted, factors),
            })
        return out

    def predict_one(self, row: dict, with_factors: bool = True) -> dict:
        return self.predict([row], with_factors)[0]

    # -- explanation -------------------------------------------------------
    def _top_factors(self, contrib_row: np.ndarray, feature_row: pd.Series,
                     k: int = 5) -> list[dict]:
        """Rank features by |SHAP contribution| (log-odds space)."""
        values = contrib_row[:-1]  # last entry is the bias/base value
        order = np.argsort(np.abs(values))[::-1][:k]

        factors = []
        for idx in order:
            name = self.feature_names[idx]
            raw = feature_row.iloc[idx]
            try:
                numeric = float(raw)
            except (TypeError, ValueError):
                numeric = 0.0
            contribution = float(values[idx])
            factors.append({
                "feature": FEATURE_LABELS.get(name, name.replace("_", " ").title()),
                "raw_feature": name,
                "value": round(numeric, 4) if np.isfinite(numeric) else 0.0,
                "contribution": round(contribution, 5),
                "direction": "INCREASES_RISK" if contribution > 0 else "REDUCES_RISK",
            })
        return factors

    def base_value(self, row: dict) -> float:
        booster = self._require()
        X = self.prepare([row])
        dm = xgb.DMatrix(X, enable_categorical=True, feature_names=self.feature_names)
        return float(booster.predict(dm, pred_contribs=True)[0][-1])

    def _recommend(self, p: float, predicted: int, factors: list[dict]) -> str:
        if not predicted:
            if p < 0.15:
                return "Pass — process is well within control. No action needed."
            return "Pass, but risk is elevated. Keep this machine under watch."

        driver = next(
            (f["raw_feature"] for f in factors if f["direction"] == "INCREASES_RISK"),
            None,
        )
        action = ACTIONS.get(driver or "", "Route the part for manual inspection.")
        urgency = "Quarantine the part immediately." if p >= 0.85 else "Route the part for manual inspection."
        return f"{urgency} {action}"

    def narrative(self, p: float, factors: list[dict]) -> str:
        up = [f for f in factors if f["direction"] == "INCREASES_RISK"][:3]
        down = [f for f in factors if f["direction"] == "REDUCES_RISK"][:2]
        parts = [f"The model puts defect probability at {p:.1%}."]
        if up:
            parts.append("Risk is driven mainly by " + ", ".join(f["feature"].lower() for f in up) + ".")
        if down:
            parts.append("Offsetting it: " + ", ".join(f["feature"].lower() for f in down) + ".")
        return " ".join(parts)

    # -- observability -----------------------------------------------------
    def latency_stats(self) -> dict:
        xs = sorted(self._latencies)
        if not xs:
            return {"count": 0, "p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0, "mean_ms": 0.0}

        def q(f: float) -> float:
            return round(xs[min(int(len(xs) * f), len(xs) - 1)], 3)

        return {
            "count": self._calls,
            "p50_ms": q(0.50),
            "p95_ms": q(0.95),
            "p99_ms": q(0.99),
            "mean_ms": round(sum(xs) / len(xs), 3),
        }

    @staticmethod
    def digest(payload: dict) -> str:
        """Stable hash of a request payload for the audit trail."""
        blob = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()[:32]


def get_inference_service() -> InferenceService:
    return InferenceService.instance()
