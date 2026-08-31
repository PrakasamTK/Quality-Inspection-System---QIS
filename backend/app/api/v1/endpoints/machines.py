"""Machine fleet: master data, live health and status control."""

from __future__ import annotations

from fastapi import APIRouter, Query, status

from app.api.deps import DbSession, WindowHours
from app.schemas.common import Message
from app.schemas.machine import (
    MachineCreate,
    MachineHealth,
    MachineImport,
    MachineOut,
    MachineStatusUpdate,
    MachineUpdate,
)
from app.services import analytics_service, machine_service
from app.services.registry_service import get_registry
from app.ws import channels

router = APIRouter(prefix="/machines", tags=["machines"])


@router.get("", response_model=list[MachineOut], summary="List all machines")
def list_machines(db: DbSession, line: str | None = Query(None),
                  status: str | None = Query(None)) -> list:
    return machine_service.list_machines(db, line=line, status=status)


@router.get("/health", response_model=list[MachineHealth],
            summary="Health score for the whole fleet")
def fleet_health(db: DbSession, hours: WindowHours) -> list[dict]:
    return machine_service.fleet_health(db, hours)


@router.get("/{machine_id}", response_model=MachineOut, summary="One machine")
def get_machine(machine_id: str, db: DbSession):
    return machine_service.get_machine(db, machine_id)


@router.get("/{machine_id}/health", response_model=MachineHealth,
            summary="Composite health score and recommendation")
def machine_health(machine_id: str, db: DbSession, hours: WindowHours) -> dict:
    return machine_service.health(db, machine_id, hours)


@router.get("/{machine_id}/trend", summary="Defect-rate trend for one machine")
def machine_trend(machine_id: str, db: DbSession, hours: WindowHours,
                  bucket: str = Query("hour", pattern="^(hour|day)$")) -> list[dict]:
    machine_service.get_machine(db, machine_id)   # 404 if unknown
    return analytics_service.machine_trend(db, machine_id, hours, bucket)


@router.patch("/{machine_id}/status", response_model=MachineOut,
              summary="Set RUNNING / IDLE / MAINTENANCE / FAULT")
async def set_status(machine_id: str, payload: MachineStatusUpdate, db: DbSession):
    m = machine_service.set_status(db, machine_id, payload.status)
    await channels.publish_machine_status({
        "machine_id": m.machine_id, "status": m.status,
        "tool_wear_min": m.tool_wear_min,
        "hours_since_maintenance": m.hours_since_maintenance,
    })
    return m


# --------------------------------------------------------------------------
# Registration
#
# The fleet lives in the database. There is no built-in machine list: register
# what you actually run. Because the model uses machine properties rather than
# machine identity, a machine registered now can be scored on its next part.
# --------------------------------------------------------------------------
@router.post("", response_model=MachineOut, status_code=status.HTTP_201_CREATED,
             summary="Register a machine")
def create_machine(payload: MachineCreate, db: DbSession):
    return machine_service.create(db, payload.model_dump())


@router.post("/import", summary="Register many machines at once")
def import_machines(payload: MachineImport, db: DbSession) -> dict:
    result = machine_service.bulk_import(
        db,
        [m.model_dump() for m in payload.machines],
        payload.replace_existing,
    )
    get_registry().refresh(db)
    return result


@router.put("/{machine_id}", response_model=MachineOut, summary="Update a machine")
def update_machine(machine_id: str, payload: MachineUpdate, db: DbSession):
    return machine_service.update(db, machine_id, payload.model_dump(exclude_unset=True))


@router.delete("/{machine_id}", response_model=Message, summary="Retire a machine")
def delete_machine(machine_id: str, db: DbSession) -> dict:
    machine_service.delete(db, machine_id)
    return {"message": f"Machine '{machine_id}' retired."}


@router.get("/types/known", summary="Machine types the model was trained on")
def known_types() -> dict:
    from app.services.inference_service import get_inference_service

    svc = get_inference_service()
    return {
        "trained_on": svc.categories.get("machine_type", []),
        "note": (
            "A machine_type outside this list is still scoreable — it is treated "
            "as an unknown category and the model falls back to the numeric "
            "process features, which carry most of the signal."
        ),
    }
