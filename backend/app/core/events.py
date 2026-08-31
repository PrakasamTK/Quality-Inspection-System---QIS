"""Application lifespan: load the model once, prepare the DB, start the feed."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.init_db import init_db
from app.db.session import session_scope
from app.services import model_service
from app.services.inference_service import get_inference_service
from app.simulator.runner import runner

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    log.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.ENV)

    # 1. model first — the seeder needs it to score history
    svc = get_inference_service()
    try:
        svc.load()
    except Exception as exc:
        log.error("Model could not be loaded: %s", exc)
        log.error("Run:  python ml/generate_dataset.py  &&  python ml/train.py")

    # 2. schema + reference data + history
    try:
        init_db(seed=True)
    except Exception:
        log.exception("Database initialisation failed")

    # 3. warm the asset registry so the inference path never hits the DB
    try:
        with session_scope() as db:
            from app.services.registry_service import get_registry

            get_registry().refresh(db)
    except Exception:
        log.exception("Asset registry could not be loaded")

    # 4. register the serving model
    if svc.is_loaded:
        try:
            with session_scope() as db:
                model_service.register(db)
                db.commit()
        except Exception:
            log.exception("Model registry write failed")

    # 5. live feed
    #
    # The simulator generates the synthetic plant's sensor mix (coolant flow,
    # vibration, humidity). AI4I's milling machine measures none of those, so
    # feeding its model simulated parts would be scoring out-of-distribution
    # data and every probability would be meaningless. Off by default there.
    if settings.SIMULATOR_ENABLED and svc.is_loaded and not settings.is_ai4i:
        await runner.start()
    elif settings.is_ai4i:
        log.info(
            "Simulator disabled: dataset=ai4i. The live feed generates the "
            "synthetic plant's sensors, which this model was not trained on."
        )

    log.info("Startup complete — API ready on port %d", settings.PORT)
    yield

    await runner.stop()
    log.info("Shutdown complete")
