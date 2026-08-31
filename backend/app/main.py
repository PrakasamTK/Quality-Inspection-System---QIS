"""FastAPI application factory for QIS."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import RedirectResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.events import lifespan
from app.core.exceptions import register_exception_handlers
from app.ws import alerts_ws, inspections_ws, machines_ws

DESCRIPTION = """
**QIS — AI Dynamic Quality Inspection System**

Predicts defect probability for a manufactured part *before* final inspection,
using in-process sensor and machine data.

* **Model** — XGBoost trained on 200,000 process records, ROC-AUC ≈ 0.94.
* **Explainability** — every prediction returns TreeSHAP contributions and a
  concrete corrective action, not just a number.
* **Real time** — three WebSocket channels stream inspections, machine
  telemetry and alerts to the operator dashboard.
* **Closed loop** — metrology results are posted back via
  `PATCH /inspections/{record_id}/ground-truth`, which drives the live
  confusion matrix and any future retraining.

WebSocket channels: `/ws/inspections`, `/ws/machines`, `/ws/alerts`.
"""


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=DESCRIPTION,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    register_exception_handlers(app)

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    app.include_router(inspections_ws.router)
    app.include_router(machines_ws.router)
    app.include_router(alerts_ws.router)

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/docs")

    return app


app = create_app()
