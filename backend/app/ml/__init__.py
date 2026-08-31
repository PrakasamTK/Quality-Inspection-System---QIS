"""Bridge to the training-time ML package.

The backend re-uses the *exact* feature-engineering code from `ml/features.py`
rather than reimplementing it. Sharing one module is what guarantees
train/serve parity — a feature can never be computed one way offline and a
different way online.
"""

from __future__ import annotations

import sys

from app.core.config import settings

_ML_DIR = str(settings.ML_DIR)
if _ML_DIR not in sys.path:
    sys.path.insert(0, _ML_DIR)

from domain import (  # noqa: E402
    DEFECT_TYPES,
    METROLOGY_COLUMNS,
    OPERATORS,
    SHIFTS,
    TARGET_COLUMN,
)
from features import (  # noqa: E402
    CATEGORICAL_RAW,
    NUMERIC_RAW,
    assert_no_leakage,
    build_features,
)

# NOTE: `MACHINES` and `PRODUCTS` from ml/domain.py are deliberately NOT
# re-exported. Those lists describe the synthetic plant the dataset generator
# simulates; they are not the backend's fleet. The backend's fleet lives in the
# database and is served by app.services.registry_service.
__all__ = [
    "DEFECT_TYPES", "METROLOGY_COLUMNS", "OPERATORS", "SHIFTS",
    "TARGET_COLUMN", "CATEGORICAL_RAW", "NUMERIC_RAW",
    "assert_no_leakage", "build_features",
]
