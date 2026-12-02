"""تمام مدل‌ها باید در اینجا import شوند تا Alembic متادیتای کامل را ببیند."""

from app.models.base import Base, utcnow
from app.models.catalog import (
    Compound,
    Machine,
    Mold,
    MoldMachineCompatibility,
    ProductionCapability,
    ProductionLine,
    Product,
)
from app.models.execution import ProductionActual, QualityInspection, ScrapRecord
from app.models.inventory import (
    ImportBatch,
    InventoryBalance,
    InventoryLocation,
    InventoryTransaction,
    MaterialReceipt,
    WorkCalendar,
)
from app.models.maintenance import MaintenanceEvent, SetupMatrix
from app.models.orders import OrderChangeLog, ProductionOrder, ProductionOrderItem
from app.models.planning import (
    PlanningJob,
    ProductionPlan,
    ScheduledOperation,
    SetupEvent,
)
from app.models.routing import (
    OperationDependency,
    OperationInput,
    ProcessStage,
    ProductRoute,
    RouteOperation,
)
from app.models.system import AppSetting, AuditLog, User
from app.models.workforce import OperatorAvailability, ShiftDefinition

__all__ = [
    "AppSetting",
    "AuditLog",
    "Base",
    "Compound",
    "ImportBatch",
    "InventoryBalance",
    "InventoryLocation",
    "InventoryTransaction",
    "Machine",
    "MaintenanceEvent",
    "MaterialReceipt",
    "Mold",
    "MoldMachineCompatibility",
    "OperationDependency",
    "OperationInput",
    "OperatorAvailability",
    "PlanningJob",
    "ProcessStage",
    "Product",
    "ProductRoute",
    "ProductionActual",
    "ProductionCapability",
    "ProductionLine",
    "ProductionOrder",
    "ProductionOrderItem",
    "ProductionPlan",
    "OrderChangeLog",
    "QualityInspection",
    "RouteOperation",
    "ScheduledOperation",
    "ScrapRecord",
    "SetupEvent",
    "SetupMatrix",
    "ShiftDefinition",
    "User",
    "WorkCalendar",
    "utcnow",
]
