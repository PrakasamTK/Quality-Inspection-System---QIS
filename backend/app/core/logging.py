"""Console logging with a compact, readable format."""

from __future__ import annotations

import logging
import sys

from app.core.config import settings

_FMT = "%(asctime)s | %(levelname)-7s | %(name)-26s | %(message)s"
_DATEFMT = "%H:%M:%S"


def configure_logging() -> None:
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(_FMT, datefmt=_DATEFMT))
    root.addHandler(handler)
    root.setLevel(settings.LOG_LEVEL.upper())

    # quiet the noisy ones
    for name in ("uvicorn.access", "watchfiles.main"):
        logging.getLogger(name).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
