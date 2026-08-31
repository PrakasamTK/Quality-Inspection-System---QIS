"""SQLAlchemy ORM models.

Importing this package registers every mapper with the declarative Base, which
is what `Base.metadata.create_all()` relies on.
"""

from app.models.alert import Alert
from app.models.audit import PredictionAudit
from app.models.batch import Batch
from app.models.inspection import Inspection
from app.models.machine import Machine
from app.models.maintenance import MaintenanceEvent
from app.models.model_registry import ModelRegistryEntry
from app.models.product import Product

__all__ = [
    "Alert",
    "Batch",
    "Inspection",
    "Machine",
    "MaintenanceEvent",
    "ModelRegistryEntry",
    "PredictionAudit",
    "Product",
]
