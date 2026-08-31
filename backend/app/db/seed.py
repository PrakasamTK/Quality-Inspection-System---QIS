"""
Bootstrap the database from data, not from a hardcoded fleet.

There is no built-in machine list. Machines and products are discovered from
whatever dataset is present in `data/`, which means pointing this system at a
different plant is a matter of supplying that plant's CSV — or of registering
assets through `POST /api/v1/machines`, which is the path a real deployment
would take.

If no dataset is present the database simply starts empty. That is a valid
state: the UI shows an empty floor and invites you to register a machine.
"""

from __future__ import annotations

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models import Batch, Inspection, Machine, Product
from app.services import batch_service, inspection_service
from app.services.inference_service import get_inference_service
from app.services.registry_service import get_registry
from app.utils.time import utcnow

log = get_logger(__name__)

SEED_ROWS = 2500
CHUNK = 500

# Columns discovery looks for. Anything missing falls back to a value derived
# from the data itself, never to a constant that assumes a particular plant.
MACHINE_COLS = ["machine_id", "machine_type", "line", "nominal_spindle_rpm", "nominal_temp_c"]
PRODUCT_COLS = ["product_code", "material_hardness_hb", "tolerance_mm"]


def _source_path():
    if settings.dataset_path.exists():
        return settings.dataset_path
    if settings.sample_path.exists():
        return settings.sample_path
    return None


def discover_assets(db: Session) -> tuple[int, int]:
    """Register every distinct machine and product found in the dataset."""
    source = _source_path()
    if source is None:
        log.info("No dataset in data/ — starting with an empty fleet.")
        return (0, 0)

    have_machines = int(db.scalar(select(func.count(Machine.id))) or 0)
    have_products = int(db.scalar(select(func.count(Product.id))) or 0)
    if have_machines and have_products:
        return (have_machines, have_products)

    try:
        header = pd.read_csv(source, nrows=0).columns.tolist()
    except Exception:
        log.exception("Could not read %s", source.name)
        return (0, 0)

    usecols = [c for c in set(MACHINE_COLS + PRODUCT_COLS) if c in header]
    if "machine_id" not in usecols:
        log.warning("%s has no machine_id column — cannot discover a fleet.", source.name)
        return (0, 0)

    df = pd.read_csv(source, usecols=usecols)

    n_machines = 0
    if not have_machines:
        for machine_id, g in df.groupby("machine_id", observed=True):
            db.add(Machine(
                machine_id=str(machine_id),
                machine_type=str(g["machine_type"].iloc[0]) if "machine_type" in g else "UNSPECIFIED",
                line=str(g["line"].iloc[0]) if "line" in g else "UNASSIGNED",
                nominal_spindle_rpm=float(g["nominal_spindle_rpm"].median())
                if "nominal_spindle_rpm" in g else 0.0,
                nominal_temp_c=float(g["nominal_temp_c"].median()) if "nominal_temp_c" in g else 0.0,
                status="RUNNING",
                machine_age_days=500.0,
                hours_since_maintenance=0.0,
                tool_wear_min=0.0,
            ))
            n_machines += 1
        log.info("Discovered %d machines from %s", n_machines, source.name)

    n_products = 0
    if not have_products and "product_code" in df.columns:
        for code, g in df.groupby("product_code", observed=True):
            db.add(Product(
                product_code=str(code),
                name=str(code),
                nominal_hardness_hb=float(g["material_hardness_hb"].median())
                if "material_hardness_hb" in g else 0.0,
                tolerance_mm=float(g["tolerance_mm"].median()) if "tolerance_mm" in g else 0.05,
            ))
            n_products += 1
        log.info("Discovered %d products from %s", n_products, source.name)

    db.commit()
    get_registry().refresh(db)
    return (n_machines or have_machines, n_products or have_products)


def seed_history(db: Session, rows: int = SEED_ROWS) -> None:
    """Score a slice of the dataset so the dashboard opens with real content."""
    if db.scalar(select(func.count(Inspection.id))):
        return

    source = _source_path()
    if source is None:
        return

    svc = get_inference_service()
    if not svc.is_loaded:
        log.warning("Model not loaded — skipping history seed.")
        return

    registry = get_registry()
    registry.ensure(db)
    if registry.is_empty:
        log.info("No machines registered — skipping history seed.")
        return

    log.info("Seeding %d historical inspections from %s ...", rows, source.name)
    df = pd.read_csv(source, parse_dates=["timestamp"]).tail(rows).copy()

    # Re-base timestamps onto the last three days so the dashboard's 24h and
    # 72h windows contain data the first time it is opened.
    span_hours = 72.0
    now = utcnow().replace(tzinfo=None)
    order = df["timestamp"].rank(method="first") - 1
    offsets = (order / max(len(df) - 1, 1)) * span_hours
    df["timestamp"] = [now - pd.Timedelta(hours=float(span_hours - o)) for o in offsets]

    inserted = 0
    for start in range(0, len(df), CHUNK):
        chunk = df.iloc[start : start + CHUNK]
        snapshots = chunk.to_dict("records")
        preds = svc.predict(snapshots, with_factors=False)

        for snap, pred in zip(snapshots, preds):
            batch_service.upsert(db, snap.get("batch_id", "B-UNASSIGNED"),
                                 snap["machine_id"], snap["product_code"],
                                 snap.get("shift", "A"))
            inspection_service.record(
                db, snap, pred, source="seed",
                actual_defect=int(snap["is_defective"]) if "is_defective" in snap else None,
                defect_type=snap.get("defect_type"),
                defect_severity=snap.get("defect_severity"),
            )
            inserted += 1
        db.commit()
        log.info("  seeded %d / %d", inserted, len(df))

    for b in db.scalars(select(Batch)):
        batch_service.refresh(db, b.batch_id)
    db.commit()
    log.info("History seed complete: %d inspections", inserted)


def seed_reference_data(db: Session) -> None:
    """Backwards-compatible alias — discovery replaced the hardcoded list."""
    discover_assets(db)
