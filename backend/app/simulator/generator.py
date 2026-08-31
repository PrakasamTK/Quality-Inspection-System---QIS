"""Generates realistic process snapshots for a running machine.

This mirrors the physics used in `ml/generate_dataset.py` so the live stream
sits in the same distribution the model was trained on — otherwise the demo
would be silently out-of-distribution and every probability would be junk.
"""

from __future__ import annotations

import random
from datetime import datetime, timezone

from app.ml import OPERATORS
from app.services.registry_service import get_registry
from app.utils.time import shift_for, utcnow

_MACHINE_STATE: dict[str, dict] = {}

TOOL_CYCLE_MIN = 150.0
PM_CYCLE_HOURS = 240.0


def _state(machine_id: str) -> dict:
    """Per-machine wear state, initialised from whatever is registered.

    The simulator has no built-in fleet either — it drives whichever machines
    exist in the database, so registering a machine is enough to see it appear
    on the live floor.
    """
    if machine_id not in _MACHINE_STATE:
        rec = get_registry().require_machine(machine_id)
        _MACHINE_STATE[machine_id] = {
            "nominal_rpm": rec["nominal_spindle_rpm"] or 1000.0,
            "nominal_temp": rec["nominal_temp_c"] or 60.0,
            "machine_type": rec["machine_type"],
            "line": rec["line"],
            "tool_wear": random.uniform(0, TOOL_CYCLE_MIN),
            "hours_since_maintenance": random.uniform(0, PM_CYCLE_HOURS),
            "age_days": max(rec["machine_age_days"], 1.0),
            "coolant_health": 1.0,
            "counter": 0,
        }
    return _MACHINE_STATE[machine_id]


def forget(machine_id: str) -> None:
    """Drop cached wear state when a machine is retired or reconfigured."""
    _MACHINE_STATE.pop(machine_id, None)


def advance(machine_id: str, minutes: float = 1.7) -> None:
    """Move the machine's wear/maintenance clocks forward one cycle."""
    st = _state(machine_id)
    st["tool_wear"] += minutes
    st["hours_since_maintenance"] += minutes / 60.0
    st["counter"] += 1

    if st["tool_wear"] >= TOOL_CYCLE_MIN * random.uniform(1.0, 1.15):
        st["tool_wear"] = random.uniform(0, 5)
    if st["hours_since_maintenance"] >= PM_CYCLE_HOURS * random.uniform(1.0, 1.1):
        st["hours_since_maintenance"] = random.uniform(0, 2)
        st["coolant_health"] = 1.0

    # coolant slowly clogs, then gets serviced
    st["coolant_health"] = max(st["coolant_health"] - random.uniform(0.0, 0.006), 0.25)
    if random.random() < 0.01:
        st["coolant_health"] = 1.0


def snapshot(machine_id: str, now: datetime | None = None) -> dict:
    """One part's worth of process data."""
    st = _state(machine_id)
    advance(machine_id)
    now = now or utcnow()

    registry = get_registry()
    codes = registry.product_codes
    if not codes:
        raise RuntimeError("No products registered — nothing to produce.")
    product = registry.require_product(random.choice(codes))
    hardness = product["nominal_hardness_hb"] + random.gauss(0, 9.0)

    ambient_temp = 27.5 + 3.2 * random.gauss(0, 1) + 2.0
    ambient_hum = max(min(58 + random.gauss(0, 7), 96), 20)

    rpm = st["nominal_rpm"] * random.gauss(1.0, 0.035)
    feed = max(min(180 + 0.0085 * st["nominal_rpm"] - 0.22 * (hardness - 200)
                   + random.gauss(0, 16), 420), 60)
    force = max(320 + 0.95 * (hardness - 180) + 0.74 * (feed - 180)
                + 0.9 * st["tool_wear"] + random.gauss(0, 34), 80)

    coolant_flow = max(17.5 * st["coolant_health"] + random.gauss(0, 2.0), 1.0)
    vibration = max(1.05 + 0.0125 * st["tool_wear"]
                    + 0.00028 * abs(rpm - st["nominal_rpm"])
                    + 0.0011 * st["age_days"] / 10.0
                    + 0.0016 * force + random.gauss(0, 0.30), 0.05)

    spindle_temp = (st["nominal_temp"] + 0.55 * (ambient_temp - 27.5)
                    + 0.030 * st["tool_wear"] + 0.0022 * force
                    - 0.42 * (coolant_flow - 17.5) + random.gauss(0, 1.9))
    coolant_temp = max(0.34 * spindle_temp + 0.42 * ambient_temp + random.gauss(0, 1.6), 10)

    pressure = max(min(168 - 0.045 * st["hours_since_maintenance"]
                       + random.gauss(0, 5.5), 240), 90)
    power = max(4.2 + 0.00042 * rpm + 0.0052 * force + 0.34 * vibration
                + random.gauss(0, 0.55), 0.5)
    cycle = max(min(95 - 0.115 * (feed - 180) + 0.055 * st["tool_wear"]
                    + random.gauss(0, 5.0), 260), 25)

    shift = shift_for(now)
    batch_no = int(now.timestamp() // (4 * 3600))

    return {
        "record_id": f"QIS-SIM-{machine_id.replace('-', '')}-{st['counter']:06d}",
        "timestamp": now,
        "machine_id": machine_id,
        "machine_type": st["machine_type"],
        "line": st["line"],
        "product_code": product["product_code"],
        "operator_id": random.choice(OPERATORS),
        "batch_id": f"B-{machine_id.split('-')[1]}-{batch_no:05d}",
        "shift": shift,
        "spindle_speed_rpm": round(rpm, 1),
        "nominal_spindle_rpm": st["nominal_rpm"],
        "feed_rate_mm_min": round(feed, 2),
        "cutting_force_n": round(force, 2),
        "vibration_rms_mm_s": round(vibration, 4),
        "tool_wear_min": round(st["tool_wear"], 2),
        "spindle_temp_c": round(spindle_temp, 2),
        "nominal_temp_c": st["nominal_temp"],
        "coolant_temp_c": round(coolant_temp, 2),
        "coolant_flow_lpm": round(coolant_flow, 2),
        "hydraulic_pressure_bar": round(pressure, 2),
        "ambient_temp_c": round(ambient_temp, 2),
        "ambient_humidity_pct": round(ambient_hum, 2),
        "power_consumption_kw": round(power, 3),
        "cycle_time_s": round(cycle, 2),
        "material_hardness_hb": round(hardness, 2),
        "machine_age_days": float(st["age_days"]),
        "hours_since_maintenance": round(st["hours_since_maintenance"], 2),
        "tolerance_mm": product["tolerance_mm"],
    }


def machine_telemetry(machine_id: str) -> dict:
    st = _state(machine_id)
    return {
        "machine_id": machine_id,
        "machine_type": st["machine_type"],
        "line": st["line"],
        "tool_wear_min": round(st["tool_wear"], 2),
        "tool_wear_pct": round(100.0 * st["tool_wear"] / TOOL_CYCLE_MIN, 1),
        "hours_since_maintenance": round(st["hours_since_maintenance"], 2),
        "coolant_health_pct": round(100.0 * st["coolant_health"], 1),
        "parts_produced": st["counter"],
    }


def reset() -> None:
    _MACHINE_STATE.clear()
