"""Feature-level introspection used by the Model Insights page."""

from __future__ import annotations

from app.services.inference_service import FEATURE_LABELS, get_inference_service


def importance(top: int = 25) -> list[dict]:
    svc = get_inference_service()
    rows = svc.importance[:top]
    return [
        {
            "feature": r["feature"],
            "label": FEATURE_LABELS.get(r["feature"], r["feature"].replace("_", " ").title()),
            "gain": r["gain"],
            "normalized": r["normalized"],
        }
        for r in rows
    ]


def feature_catalogue() -> list[dict]:
    """Every feature the model consumes, with a plain-English description."""
    svc = get_inference_service()
    engineered = set(svc.feature_names) - set(svc.meta.get("categorical_features", []))
    catalogue = []
    for name in svc.feature_names:
        catalogue.append({
            "feature": name,
            "label": FEATURE_LABELS.get(name, name.replace("_", " ").title()),
            "kind": "categorical" if name in svc.categories else "numeric",
            "engineered": name not in _RAW_SET,
        })
    return catalogue


_RAW_SET = {
    "spindle_speed_rpm", "nominal_spindle_rpm", "feed_rate_mm_min", "cutting_force_n",
    "vibration_rms_mm_s", "tool_wear_min", "spindle_temp_c", "nominal_temp_c",
    "coolant_temp_c", "coolant_flow_lpm", "hydraulic_pressure_bar", "ambient_temp_c",
    "ambient_humidity_pct", "power_consumption_kw", "cycle_time_s",
    "material_hardness_hb", "machine_age_days", "hours_since_maintenance",
    "tolerance_mm", "machine_id", "machine_type", "line", "product_code", "shift",
}


def leakage_policy() -> dict:
    from app.ml import METROLOGY_COLUMNS

    return {
        "excluded_columns": METROLOGY_COLUMNS,
        "reason": (
            "Metrology results are produced after the part is machined. They are "
            "unavailable at prediction time, so including them would leak the "
            "label and inflate offline scores."
        ),
        "enforced_by": "ml/features.py :: assert_no_leakage()",
    }
