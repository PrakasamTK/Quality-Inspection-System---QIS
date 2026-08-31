"""Enumerations shared by the API layer and the frontend."""

from __future__ import annotations

from enum import Enum


class InspectionResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    REWORK = "REWORK"


class RiskBand(str, Enum):
    LOW = "LOW"
    ELEVATED = "ELEVATED"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AlertSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertKind(str, Enum):
    HIGH_RISK_PART = "HIGH_RISK_PART"
    CONSECUTIVE_FAILURES = "CONSECUTIVE_FAILURES"
    TOOL_WEAR = "TOOL_WEAR"
    COOLANT_STARVATION = "COOLANT_STARVATION"
    THERMAL_EXCURSION = "THERMAL_EXCURSION"
    MAINTENANCE_DUE = "MAINTENANCE_DUE"


class MachineStatus(str, Enum):
    RUNNING = "RUNNING"
    IDLE = "IDLE"
    MAINTENANCE = "MAINTENANCE"
    FAULT = "FAULT"


RISK_BANDS: list[tuple[float, RiskBand]] = [
    (0.85, RiskBand.CRITICAL),
    (0.60, RiskBand.HIGH),
    (0.30, RiskBand.ELEVATED),
    (0.00, RiskBand.LOW),
]


def risk_band(p: float) -> RiskBand:
    for cutoff, band in RISK_BANDS:
        if p >= cutoff:
            return band
    return RiskBand.LOW
