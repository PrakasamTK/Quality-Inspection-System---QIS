"""
QIS — asset registry.

The single source of truth for which machines and products exist is the
**database**, not a Python list. This service keeps a small in-memory cache of
that table so the inference hot path does not hit the DB for every prediction,
and invalidates it whenever a machine or product is created, updated or
removed.

Why this exists
---------------
An earlier version hardcoded a twelve-machine fleet in `ml/domain.py` and
seeded from it. That is fine for a demo and wrong for anything else: a plant
adds machines, retires them, and runs assets this codebase has never heard of.
Registering a machine is now a normal API call, and because the model no longer
consumes `machine_id` as a feature (see `ml/features.py`), a machine registered
one minute ago can be scored the next — no retraining, no cold start.
"""

from __future__ import annotations

import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models import Machine, Product

log = get_logger(__name__)


class AssetRegistry:
    _instance: "AssetRegistry | None" = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self._machines: dict[str, dict[str, Any]] = {}
        self._products: dict[str, dict[str, Any]] = {}
        self._loaded = False

    @classmethod
    def instance(cls) -> "AssetRegistry":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    # -- cache management --------------------------------------------------
    def refresh(self, db: Session) -> None:
        self._machines = {
            m.machine_id: {
                "machine_id": m.machine_id,
                "machine_type": m.machine_type,
                "line": m.line,
                "nominal_spindle_rpm": float(m.nominal_spindle_rpm),
                "nominal_temp_c": float(m.nominal_temp_c),
                "machine_age_days": float(m.machine_age_days),
                "status": m.status,
            }
            for m in db.scalars(select(Machine))
        }
        self._products = {
            p.product_code: {
                "product_code": p.product_code,
                "name": p.name,
                "nominal_hardness_hb": float(p.nominal_hardness_hb),
                "tolerance_mm": float(p.tolerance_mm),
            }
            for p in db.scalars(select(Product))
        }
        self._loaded = True
        log.info(
            "Asset registry loaded: %d machines, %d products",
            len(self._machines),
            len(self._products),
        )

    def invalidate(self) -> None:
        self._loaded = False

    def ensure(self, db: Session) -> None:
        if not self._loaded:
            self.refresh(db)

    # -- lookups -----------------------------------------------------------
    @property
    def machine_ids(self) -> list[str]:
        return sorted(self._machines)

    @property
    def machine_types(self) -> list[str]:
        return sorted({m["machine_type"] for m in self._machines.values()})

    @property
    def product_codes(self) -> list[str]:
        return sorted(self._products)

    @property
    def is_empty(self) -> bool:
        return not self._machines

    def machine(self, machine_id: str) -> dict[str, Any] | None:
        return self._machines.get(machine_id)

    def product(self, product_code: str) -> dict[str, Any] | None:
        return self._products.get(product_code)

    def running_machines(self) -> list[dict[str, Any]]:
        return [m for m in self._machines.values() if m["status"] == "RUNNING"]

    def require_machine(self, machine_id: str) -> dict[str, Any]:
        m = self._machines.get(machine_id)
        if m is None:
            raise NotFoundError(
                f"Machine '{machine_id}' is not registered. Create it with "
                f"POST /api/v1/machines, or send nominal_spindle_rpm and "
                f"nominal_temp_c in the request to score it without registering.",
                {"registered_machines": self.machine_ids[:20]},
            )
        return m

    def require_product(self, product_code: str) -> dict[str, Any]:
        p = self._products.get(product_code)
        if p is None:
            raise NotFoundError(
                f"Product '{product_code}' is not registered. Create it with "
                f"POST /api/v1/products, or send tolerance_mm in the request.",
                {"registered_products": self.product_codes[:20]},
            )
        return p

    # -- resolution used by the inference hot path -------------------------
    def resolve(self, row: dict[str, Any]) -> dict[str, Any]:
        """Fill in machine/product attributes the caller did not supply.

        Explicit values in the payload always win — that is what lets an
        unregistered machine be scored by describing it inline.
        """
        out = dict(row)

        needs_machine = any(
            out.get(k) is None
            for k in ("nominal_spindle_rpm", "nominal_temp_c", "machine_type")
        )
        if needs_machine:
            m = self.require_machine(str(out.get("machine_id", "")))
            out.setdefault("machine_type", m["machine_type"])
            out.setdefault("line", m["line"])
            for k in ("nominal_spindle_rpm", "nominal_temp_c"):
                if out.get(k) is None:
                    out[k] = m[k]
            if out.get("machine_age_days") is None:
                out["machine_age_days"] = m["machine_age_days"]

        if out.get("tolerance_mm") is None:
            p = self.require_product(str(out.get("product_code", "")))
            out["tolerance_mm"] = p["tolerance_mm"]
            if out.get("material_hardness_hb") is None:
                out["material_hardness_hb"] = p["nominal_hardness_hb"]

        out.setdefault("line", "UNASSIGNED")
        return out


def get_registry() -> AssetRegistry:
    return AssetRegistry.instance()
