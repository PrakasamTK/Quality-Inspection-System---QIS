"""Rules engine that turns predictions and sensor states into operator alerts.

The model gives a probability; an alert gives a *reason and an action*. Keeping
the rules here (rather than inside the model) means quality engineers can tune
thresholds without retraining anything.
"""

from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import AlertKind, AlertSeverity
from app.core.exceptions import NotFoundError
from app.models import Alert, Machine
from app.utils.pagination import Page
from app.utils.time import hours_ago, utcnow

TOOL_WEAR_LIMIT_MIN = 140.0
COOLANT_MIN_LPM = 10.0
THERMAL_EXCURSION_C = 9.0
PM_INTERVAL_HOURS = 240.0


def _new_id(db: Session) -> str:
    n = int(db.scalar(select(func.count(Alert.id))) or 0)
    return f"ALT-{n + 1:07d}"


def raise_alert(db: Session, machine_id: str, kind: AlertKind, severity: AlertSeverity,
                message: str, *, metric_name: str | None = None,
                metric_value: float | None = None, threshold: float | None = None,
                related_record_id: str | None = None,
                dedupe_minutes: int = 10) -> Alert | None:
    """Create an alert unless an identical one is already open and recent."""
    cutoff = hours_ago(dedupe_minutes / 60.0).replace(tzinfo=None)
    existing = db.scalar(
        select(Alert).where(
            Alert.machine_id == machine_id,
            Alert.kind == kind.value,
            Alert.acknowledged == 0,
            Alert.raised_at >= cutoff,
        )
    )
    if existing:
        return None

    machine = db.scalar(select(Machine).where(Machine.machine_id == machine_id))
    alert = Alert(
        alert_id=_new_id(db),
        raised_at=utcnow().replace(tzinfo=None),
        machine_pk=machine.id if machine else None,
        machine_id=machine_id,
        kind=kind.value,
        severity=severity.value,
        message=message,
        metric_name=metric_name,
        metric_value=metric_value,
        threshold=threshold,
        related_record_id=related_record_id,
    )
    db.add(alert)
    db.flush()
    return alert


def _reading(snapshot: dict, field: str) -> float | None:
    """A sensor value, or None if this machine does not measure it.

    Rules must skip on None rather than substitute a default. A machine with no
    coolant sensor has not starved its coolant, and inventing a value here
    would raise alerts nobody can act on.
    """
    value = snapshot.get(field)
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return None if num != num else num


def evaluate(db: Session, snapshot: dict, prediction: dict) -> list[Alert]:
    """Run every applicable rule against one scored part.

    Rules whose input sensor is absent are skipped, not defaulted — see
    `_reading`. This is what lets the same rules engine run over a plant that
    measures fifteen signals and one that measures five.
    """
    machine_id = snapshot["machine_id"]
    created: list[Alert] = []
    p = prediction["defect_probability"]

    if p >= settings.ALERT_RISK_THRESHOLD:
        sev = AlertSeverity.CRITICAL if p >= 0.9 else AlertSeverity.WARNING
        a = raise_alert(
            db, machine_id, AlertKind.HIGH_RISK_PART, sev,
            f"Part scored {p:.0%} defect probability — above the {settings.ALERT_RISK_THRESHOLD:.0%} action limit.",
            metric_name="defect_probability", metric_value=round(p, 4),
            threshold=settings.ALERT_RISK_THRESHOLD,
            related_record_id=snapshot.get("record_id"),
        )
        if a:
            created.append(a)

    machine = db.scalar(select(Machine).where(Machine.machine_id == machine_id))
    if machine and machine.consecutive_fails >= settings.ALERT_CONSECUTIVE_FAILS:
        a = raise_alert(
            db, machine_id, AlertKind.CONSECUTIVE_FAILURES, AlertSeverity.CRITICAL,
            f"{machine.consecutive_fails} consecutive parts flagged on {machine_id}. "
            "Stop and inspect the setup.",
            metric_name="consecutive_fails",
            metric_value=float(machine.consecutive_fails),
            threshold=float(settings.ALERT_CONSECUTIVE_FAILS),
        )
        if a:
            created.append(a)

    wear = _reading(snapshot, "tool_wear_min")
    if wear is not None and wear >= TOOL_WEAR_LIMIT_MIN:
        a = raise_alert(
            db, machine_id, AlertKind.TOOL_WEAR, AlertSeverity.WARNING,
            f"Tool wear at {wear:.0f} min — past the {TOOL_WEAR_LIMIT_MIN:.0f} min change interval.",
            metric_name="tool_wear_min", metric_value=wear, threshold=TOOL_WEAR_LIMIT_MIN,
        )
        if a:
            created.append(a)

    flow = _reading(snapshot, "coolant_flow_lpm")
    if flow is not None and flow < COOLANT_MIN_LPM:
        a = raise_alert(
            db, machine_id, AlertKind.COOLANT_STARVATION, AlertSeverity.CRITICAL,
            f"Coolant flow {flow:.1f} L/min is below the {COOLANT_MIN_LPM:.0f} L/min minimum. "
            "Check nozzle and filter.",
            metric_name="coolant_flow_lpm", metric_value=flow, threshold=COOLANT_MIN_LPM,
        )
        if a:
            created.append(a)

    from app.services.registry_service import get_registry

    registered = get_registry().machine(machine_id)
    if registered is None:
        return created
    nominal_temp = registered["nominal_temp_c"]
    spindle_temp = _reading(snapshot, "spindle_temp_c")
    dev = abs(spindle_temp - nominal_temp) if spindle_temp is not None else None
    if dev is not None and dev >= THERMAL_EXCURSION_C:
        a = raise_alert(
            db, machine_id, AlertKind.THERMAL_EXCURSION, AlertSeverity.WARNING,
            f"Spindle is {dev:.1f} °C off its {nominal_temp:.0f} °C setpoint.",
            metric_name="thermal_deviation_c", metric_value=round(dev, 2),
            threshold=THERMAL_EXCURSION_C,
        )
        if a:
            created.append(a)

    hsm = _reading(snapshot, "hours_since_maintenance")
    if hsm is not None and hsm >= PM_INTERVAL_HOURS:
        a = raise_alert(
            db, machine_id, AlertKind.MAINTENANCE_DUE, AlertSeverity.INFO,
            f"{machine_id} is {hsm - PM_INTERVAL_HOURS:.0f} h past its preventive maintenance window.",
            metric_name="hours_since_maintenance", metric_value=hsm,
            threshold=PM_INTERVAL_HOURS, dedupe_minutes=120,
        )
        if a:
            created.append(a)

    return created


def query(db: Session, page: Page, *, machine_id: str | None = None,
          severity: str | None = None, kind: str | None = None,
          open_only: bool = False, hours: int | None = None) -> dict:
    def apply(stmt):
        if machine_id:
            stmt = stmt.where(Alert.machine_id == machine_id)
        if severity:
            stmt = stmt.where(Alert.severity == severity)
        if kind:
            stmt = stmt.where(Alert.kind == kind)
        if open_only:
            stmt = stmt.where(Alert.acknowledged == 0)
        if hours:
            stmt = stmt.where(Alert.raised_at >= hours_ago(hours).replace(tzinfo=None))
        return stmt

    total = int(db.scalar(apply(select(func.count(Alert.id)))) or 0)
    items = list(db.scalars(
        apply(select(Alert)).order_by(desc(Alert.raised_at))
        .limit(page.limit).offset(page.offset)
    ))
    return {"items": items, "total": total, "limit": page.limit,
            "offset": page.offset, "has_more": page.offset + len(items) < total}


def acknowledge(db: Session, alert_id: str, by: str) -> Alert:
    alert = db.scalar(select(Alert).where(Alert.alert_id == alert_id))
    if alert is None:
        raise NotFoundError(f"Alert '{alert_id}' not found.")
    alert.acknowledged = 1
    alert.acknowledged_at = utcnow().replace(tzinfo=None)
    alert.acknowledged_by = by
    db.flush()
    return alert


def acknowledge_all(db: Session, machine_id: str | None, by: str) -> int:
    stmt = select(Alert).where(Alert.acknowledged == 0)
    if machine_id:
        stmt = stmt.where(Alert.machine_id == machine_id)
    rows = list(db.scalars(stmt))
    now = utcnow().replace(tzinfo=None)
    for a in rows:
        a.acknowledged = 1
        a.acknowledged_at = now
        a.acknowledged_by = by
    db.flush()
    return len(rows)


def summary(db: Session, hours: int = 24) -> dict:
    since = hours_ago(hours).replace(tzinfo=None)
    rows = list(db.scalars(select(Alert).where(Alert.raised_at >= since)))
    by_kind: dict[str, int] = {}
    for a in rows:
        by_kind[a.kind] = by_kind.get(a.kind, 0) + 1
    return {
        "total": len(rows),
        "open": sum(1 for a in rows if not a.acknowledged),
        "critical": sum(1 for a in rows if a.severity == "CRITICAL"),
        "warning": sum(1 for a in rows if a.severity == "WARNING"),
        "info": sum(1 for a in rows if a.severity == "INFO"),
        "by_kind": by_kind,
    }
