"""Pydantic request/response contracts.

Schemas are deliberately separate from ORM models: the database shape and the
API shape evolve for different reasons, and coupling them makes both harder to
change.
"""

from app.schemas.alert import AlertAck, AlertOut, AlertSummary
from app.schemas.analytics import (
    ConfusionMatrixOut,
    ControlChartPoint,
    CostImpact,
    KpiSnapshot,
    LiveScoreboard,
    ParetoItem,
    RiskDistributionBin,
    TrendPoint,
)
from app.schemas.batch import BatchDecision, BatchDetail, BatchOut
from app.schemas.common import (
    CountByKey,
    ErrorResponse,
    Message,
    Paginated,
    RateByKey,
)
from app.schemas.inspection import (
    GroundTruthUpdate,
    InspectionDetail,
    InspectionOut,
)
from app.schemas.machine import (
    MachineHealth,
    MachineOut,
    MachineStatusUpdate,
    MachineTrendPoint,
)
from app.schemas.model_info import (
    FeatureImportanceItem,
    ModelInfo,
    ModelMetrics,
    ThresholdSimulation,
    ThresholdSweepItem,
)
from app.schemas.prediction import (
    AuditEntry,
    BatchPredictionRequest,
    BatchPredictionResponse,
    ExplainResponse,
    PredictionResponse,
    ProcessSnapshot,
)
from app.schemas.product import ProductOut, ProductQuality
from app.schemas.ws import ChannelStats, WSEnvelope

__all__ = [
    "AlertAck", "AlertOut", "AlertSummary", "AuditEntry", "BatchDecision",
    "BatchDetail", "BatchOut", "BatchPredictionRequest", "BatchPredictionResponse",
    "ChannelStats", "ConfusionMatrixOut", "ControlChartPoint", "CostImpact",
    "CountByKey", "ErrorResponse", "ExplainResponse", "FeatureImportanceItem",
    "GroundTruthUpdate", "InspectionDetail", "InspectionOut", "KpiSnapshot",
    "LiveScoreboard", "MachineHealth", "MachineOut", "MachineStatusUpdate",
    "MachineTrendPoint", "Message", "ModelInfo", "ModelMetrics", "Paginated",
    "ParetoItem", "PredictionResponse", "ProcessSnapshot", "ProductOut",
    "ProductQuality", "RateByKey", "RiskDistributionBin", "ThresholdSimulation",
    "ThresholdSweepItem", "TrendPoint", "WSEnvelope",
]
