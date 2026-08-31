"""Machine master data lookups and live health scoring."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.constants import MachineStatus
from app.core.exceptions import NotFoundError, ValidationError
from app.models import Alert, Inspection, Machine
from app.services.registry_service import get_registry
from app.utils.stats import clamp, safe_div
from app.utils.time import hours_ago

TOOL_CHANGE_INTERVAL_MIN = 150.0
PM_INTERVAL_HOURS = 240.0


def nominal_for(machine_id: str) -> tuple[float, float]:
    """(nominal_rpm, nominal_temp) for a registered machine."""
    m = get_registry().require_machine(machine_id)
    return (m["nominal_spindle_rpm"], m["nominal_temp_c"])


def tolerance_for(product_code: str) -> float:
    return get_registry().require_product(product_code)["tolerance_mm"]


def list_machines(db: Session, line: str | None = None,
                  status: str | None = None) -> list[Machine]:
    stmt = select(Machine)
    if line:
        stmt = stmt.where(Machine.line == line)
    if status:
        stmt = stmt.where(Machine.status == status)
    return list(db.scalars(stmt.order_by(Machine.machine_id)))


def get_machine(db: Session, machine_id: str) -> Machine:
    m = db.scalar(select(Machine).where(Machine.machine_id == machine_id))
    if m is None:
        raise NotFoundError(f"Machine '{machine_id}' not found.")
    return m


def set_status(db: Session, machine_id: str, status: str) -> Machine:
    m = get_machine(db, machine_id)
    m.status = MachineStatus(status).value
    if status == MachineStatus.MAINTENANCE.value:
        m.hours_since_maintenance = 0.0
        m.tool_wear_min = 0.0
        m.consecutive_fails = 0
    db.flush()
    return m


def health(db: Session, machine_id: str, window_hours: int = 24) -> dict:
    """Composite health score an operator can act on."""
    m = get_machine(db, machine_id)
    since = hours_ago(window_hours)

    row = db.execute(
        select(
            func.count(Inspection.id),
            func.sum(Inspection.predicted_defect),
            func.avg(Inspection.defect_probability),
        ).where(Inspection.machine_id == machine_id, Inspection.inspected_at >= since)
    ).one()
    inspected, defects, mean_risk = int(row[0] or 0), int(row[1] or 0), float(row[2] or 0.0)

    open_alerts = int(db.scalar(
        select(func.count(Alert.id)).where(
            Alert.machine_id == machine_id, Alert.acknowledged == 0
        )
    ) or 0)

    tool_wear_pct = clamp(100.0 * m.tool_wear_min / TOOL_CHANGE_INTERVAL_MIN, 0, 200)
    pm_due_in = max(PM_INTERVAL_HOURS - m.hours_since_maintenance, 0.0)
    defect_rate = safe_div(defects, inspected)

    # 100 = nominal. Each driver removes points.
    score = 100.0
    score -= clamp(tool_wear_pct * 0.25, 0, 30)
    score -= clamp(defect_rate * 250.0, 0, 30)
    score -= clamp(mean_risk * 40.0, 0, 20)
    score -= clamp(open_alerts * 4.0, 0, 15)
    if m.status == MachineStatus.FAULT.value:
        score -= 25.0
    score = clamp(score, 0.0, 100.0)

    if score >= 80:
        rec = "Nominal — continue production."
    elif score >= 60:
        rec = "Watch. Review setup at the next batch changeover."
    elif score >= 40:
        rec = "Degraded. Schedule a tool change and coolant check this shift."
    else:
        rec = "Critical. Stop the machine and raise a maintenance work order."

    return {
        "machine_id": m.machine_id,
        "machine_type": m.machine_type,
        "line": m.line,
        "status": m.status,
        "health_score": round(score, 1),
        "tool_wear_pct": round(tool_wear_pct, 1),
        "maintenance_due_in_hours": round(pm_due_in, 1),
        "inspected_24h": inspected,
        "defects_24h": defects,
        "defect_rate_24h": round(defect_rate, 4),
        "mean_risk_24h": round(mean_risk, 4),
        "open_alerts": open_alerts,
        "recommendation": rec,
    }


def fleet_health(db: Session, window_hours: int = 24) -> list[dict]:
    return [health(db, m.machine_id, window_hours) for m in list_machines(db)]


def touch(db: Session, machine_id: str, *, tool_wear: float | None = None,
          hours_since_maintenance: float | None = None,
          failed: bool = False) -> Machine | None:
    """Update live runtime counters after an inspection."""
    m = db.scalar(select(Machine).where(Machine.machine_id == machine_id))
    if m is None:
        return None
    from app.utils.time import utcnow

    m.last_seen_at = utcnow()
    if tool_wear is not None:
        m.tool_wear_min = tool_wear
    if hours_since_maintenance is not None:
        m.hours_since_maintenance = hours_since_maintenance
    m.consecutive_fails = m.consecutive_fails + 1 if failed else 0
    return m


# --------------------------------------------------------------------------
# Registration — the fleet is data, not code
# --------------------------------------------------------------------------
def create(db: Session, payload: dict) -> Machine:
    """Register a new machine. Scoreable immediately: the model consumes
    machine *properties*, never machine identity, so there is no cold start
    and no retraining step."""
    existing = db.scalar(select(Machine).where(Machine.machine_id == payload["machine_id"]))
    if existing is not None:
        raise ValidationError(
            f"Machine '{payload['machine_id']}' is already registered. "
            "Use PUT to change it.",
        )
    machine = Machine(**payload)
    db.add(machine)
    db.flush()
    get_registry().refresh(db)
    return machine


def update(db: Session, machine_id: str, changes: dict) -> Machine:
    machine = get_machine(db, machine_id)
    for key, value in changes.items():
        if value is not None:
            setattr(machine, key, value)
    db.flush()
    get_registry().refresh(db)
    return machine


def delete(db: Session, machine_id: str) -> None:
    """Remove a machine and its history. Retiring an asset is a normal event."""
    machine = get_machine(db, machine_id)
    db.delete(machine)
    db.flush()
    get_registry().refresh(db)


def bulk_import(db: Session, machines: list[dict], replace_existing: bool) -> dict:
    created, updated, skipped = 0, 0, 0
    for spec in machines:
        existing = db.scalar(select(Machine).where(Machine.machine_id == spec["machine_id"]))
        if existing is None:
            db.add(Machine(**spec))
            created += 1
        elif replace_existing:
            for key, value in spec.items():
                setattr(existing, key, value)
            updated += 1
        else:
            skipped += 1
    db.flush()
    get_registry().refresh(db)
    return {"created": created, "updated": updated, "skipped": skipped}
