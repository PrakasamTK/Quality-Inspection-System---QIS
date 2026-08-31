"""Operator alerts."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import DbSession, Pagination, WindowHours
from app.schemas.alert import AlertAck, AlertOut, AlertSummary
from app.schemas.common import Message
from app.services import alert_service
from app.ws import channels

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", summary="Paginated alert feed")
def list_alerts(db: DbSession, page: Pagination,
                machine_id: str | None = Query(None),
                severity: str | None = Query(None, pattern="^(INFO|WARNING|CRITICAL)$"),
                kind: str | None = Query(None),
                open_only: bool = Query(False),
                hours: int | None = Query(None, ge=1, le=8760)) -> dict:
    res = alert_service.query(db, page, machine_id=machine_id, severity=severity,
                              kind=kind, open_only=open_only, hours=hours)
    res["items"] = [AlertOut.model_validate(a).model_dump() for a in res["items"]]
    return res


@router.get("/summary", response_model=AlertSummary, summary="Alert counts by severity and kind")
def summary(db: DbSession, hours: WindowHours) -> dict:
    return alert_service.summary(db, hours)


@router.post("/{alert_id}/acknowledge", response_model=AlertOut,
             summary="Acknowledge one alert")
async def acknowledge(alert_id: str, payload: AlertAck, db: DbSession):
    a = alert_service.acknowledge(db, alert_id, payload.acknowledged_by)
    await channels.publish_alert_ack({
        "alert_id": a.alert_id, "machine_id": a.machine_id,
        "acknowledged_by": a.acknowledged_by,
    })
    return a


@router.post("/acknowledge-all", response_model=Message,
             summary="Acknowledge every open alert (optionally per machine)")
def acknowledge_all(payload: AlertAck, db: DbSession,
                    machine_id: str | None = Query(None)) -> dict:
    n = alert_service.acknowledge_all(db, machine_id, payload.acknowledged_by)
    return {"message": f"Acknowledged {n} alert(s)."}
