"""QIS backend entry point.

    python run.py                 # dev server with reload
    python run.py --no-reload     # production-ish
"""
from __future__ import annotations

import argparse

import uvicorn

from app.core.config import settings


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the QIS API server")
    ap.add_argument("--host", default=settings.HOST)
    ap.add_argument("--port", type=int, default=settings.PORT)
    ap.add_argument("--no-reload", action="store_true")
    args = ap.parse_args()

    print(f"  QIS API   ->  http://{args.host}:{args.port}")
    print(f"  Swagger   ->  http://{args.host}:{args.port}/docs")
    print(f"  Health    ->  http://{args.host}:{args.port}/api/v1/health")

    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=not args.no_reload,
        log_level=settings.LOG_LEVEL.lower(),
    )


if __name__ == "__main__":
    main()
