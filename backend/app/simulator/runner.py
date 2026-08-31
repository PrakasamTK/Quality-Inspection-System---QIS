"""The asyncio background task that drives the live dashboard.

Every tick it scores a few parts, persists them, runs the alert rules and
pushes frames onto all three WebSocket channels. Ground truth is written back
for a fraction of parts to imitate metrology arriving later — that is what
keeps the live confusion matrix populated.
"""

from __future__ import annotations

import asyncio
import random

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import session_scope
from app.services import alert_service, analytics_service, batch_service, inspection_service
from app.services.inference_service import get_inference_service
from app.services.registry_service import get_registry
from app.simulator import generator
from app.ws import channels

log = get_logger(__name__)

GROUND_TRUTH_PROBABILITY = 0.55   # share of parts that get metrology back
KPI_EVERY_N_TICKS = 5


class SimulatorRunner:
    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._running = False
        self._ticks = 0
        self._parts = 0

    @property
    def running(self) -> bool:
        return self._running

    def status(self) -> dict:
        return {
            "running": self._running,
            "enabled": settings.SIMULATOR_ENABLED,
            "ticks": self._ticks,
            "parts_produced": self._parts,
            "interval_seconds": settings.SIMULATOR_INTERVAL_SECONDS,
            "parts_per_tick": settings.SIMULATOR_PARTS_PER_TICK,
        }

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop())
        log.info("Simulator started (every %.1fs, %d parts/tick)",
                 settings.SIMULATOR_INTERVAL_SECONDS, settings.SIMULATOR_PARTS_PER_TICK)

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        log.info("Simulator stopped")

    # ------------------------------------------------------------------
    async def _loop(self) -> None:
        try:
            while self._running:
                try:
                    await self._tick()
                except Exception:
                    log.exception("Simulator tick failed; continuing")
                await asyncio.sleep(settings.SIMULATOR_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            raise

    async def _tick(self) -> None:
        self._ticks += 1
        svc = get_inference_service()
        if not svc.is_loaded:
            return

        with session_scope() as db:
            registry = get_registry()
            registry.ensure(db)
            if not registry.product_codes:
                return
            running = [m["machine_id"] for m in registry.running_machines()]
            if not running:
                return

            chosen = random.sample(running, min(settings.SIMULATOR_PARTS_PER_TICK, len(running)))
            snapshots = [generator.snapshot(mid) for mid in chosen]
            predictions = svc.predict(snapshots, with_factors=True)

            frames, alert_frames = [], []
            for snap, pred in zip(snapshots, predictions):
                batch_service.upsert(db, snap["batch_id"], snap["machine_id"],
                                     snap["product_code"], snap["shift"])

                truth = None
                if random.random() < GROUND_TRUTH_PROBABILITY:
                    # metrology agrees with the underlying process most of the time
                    p = pred["defect_probability"]
                    truth = int(random.random() < p)

                insp = inspection_service.record(
                    db, snap, pred, source="simulator",
                    actual_defect=truth,
                    defect_type=(random.choice(
                        ["DIMENSIONAL", "SURFACE_FINISH", "CRACK", "CONTAMINATION", "WARPAGE"]
                    ) if truth else ("NONE" if truth is not None else None)),
                    defect_severity=("MAJOR" if truth else ("NONE" if truth is not None else None)),
                )
                batch_service.refresh(db, snap["batch_id"])

                for alert in alert_service.evaluate(db, snap, pred):
                    alert_frames.append({
                        "alert_id": alert.alert_id,
                        "machine_id": alert.machine_id,
                        "kind": alert.kind,
                        "severity": alert.severity,
                        "message": alert.message,
                        "metric_name": alert.metric_name,
                        "metric_value": alert.metric_value,
                        "threshold": alert.threshold,
                        "raised_at": alert.raised_at.isoformat(),
                    })

                frames.append({
                    "record_id": insp.record_id,
                    "inspected_at": insp.inspected_at.isoformat(),
                    "machine_id": insp.machine_id,
                    "product_code": insp.product_code,
                    "batch_id": insp.batch_id,
                    "shift": insp.shift,
                    "defect_probability": insp.defect_probability,
                    "predicted_defect": insp.predicted_defect,
                    "verdict": pred["verdict"],
                    "risk_band": insp.risk_band,
                    "threshold_used": insp.threshold_used,
                    "inference_ms": insp.inference_ms,
                    "actual_defect": insp.actual_defect,
                    "top_factors": pred["top_factors"][:3],
                    "recommendation": pred["recommendation"],
                })

            db.commit()
            self._parts += len(frames)

            telemetry = [generator.machine_telemetry(mid) for mid in chosen]
            kpis = analytics_service.kpis(db, hours=24) if self._ticks % KPI_EVERY_N_TICKS == 0 else None

        for frame in frames:
            await channels.publish_inspection(frame)
        for t in telemetry:
            await channels.publish_machine_tick(t)
        for a in alert_frames:
            await channels.publish_alert(a)
        if kpis:
            await channels.publish_kpis(kpis)


runner = SimulatorRunner()
