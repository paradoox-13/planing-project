import enum


class Priority(str, enum.Enum):
    NORMAL = "normal"
    IMPORTANT = "important"
    URGENT = "urgent"


class OrderStatus(str, enum.Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class PlanStatus(str, enum.Enum):
    DRAFT = "draft"
    PLANNED = "planned"
    APPROVED = "approved"
    RELEASED = "released"
    IN_PROGRESS = "in_progress"
    PARTIALLY_COMPLETED = "partially_completed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"


class PlanningJobStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    FEASIBLE = "feasible"
    OPTIMAL = "optimal"
    INFEASIBLE = "infeasible"
    UNKNOWN = "unknown"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OperationStatus(str, enum.Enum):
    PLANNED = "planned"
    RELEASED = "released"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"


class MachineStatus(str, enum.Enum):
    READY = "ready"
    RUNNING = "running"
    RESERVED = "reserved"
    BROKEN = "broken"
    REPAIRING = "repairing"
    SCHEDULED_SERVICE = "scheduled_service"
    OUT_OF_SERVICE = "out_of_service"
    INACTIVE = "inactive"


class MoldStatus(str, enum.Enum):
    READY = "ready"
    INSTALLED = "installed"
    BROKEN = "broken"
    REPAIRING = "repairing"
    INACTIVE = "inactive"


class LineType(str, enum.Enum):
    PRESS = "press"
    METAL = "metal"
    PREPARATION = "preparation"
    GLUE = "glue"
    POLYMER = "polymer"
    FINISHING = "finishing"
    CNC = "cnc"
    MACHINING = "machining"
    OTHER = "other"


class LocationType(str, enum.Enum):
    RAW_WAREHOUSE = "raw_warehouse"
    LINE = "line"
    WIP_WAREHOUSE = "wip_warehouse"
    PRODUCT_WAREHOUSE = "product_warehouse"
    SHIPPING = "shipping"
    QUARANTINE = "quarantine"
    OTHER = "other"


class ItemType(str, enum.Enum):
    PRODUCT = "product"
    SEMI_FINISHED = "semi_finished"
    METAL_PART = "metal_part"
    RAW_MATERIAL = "raw_material"
    COMPOUND = "compound"


class TransactionType(str, enum.Enum):
    RECEIPT = "receipt"
    ISSUE = "issue"
    TRANSFER = "transfer"
    CONSUMPTION = "consumption"
    PRODUCTION = "production"
    SCRAP = "scrap"
    ADJUSTMENT = "adjustment"
    RETURN_TO_PRODUCTION = "return_to_production"
    QUALITY_HOLD = "quality_hold"
    SHIPMENT = "shipment"


class SetupType(str, enum.Enum):
    NONE = "none"
    PRODUCT_CHANGE = "product_change"
    MOLD_CHANGE = "mold_change"
    COMPOUND_CHANGE = "compound_change"
    TOOL_CHANGE = "tool_change"
    FULL = "full"


class DependencyType(str, enum.Enum):
    FINISH_TO_START = "finish_to_start"
    MATERIAL = "material"
    OPERATION = "operation"


class InputRelationType(str, enum.Enum):
    REQUIRED = "required"
    ALTERNATIVE = "alternative"


class EquipmentType(str, enum.Enum):
    MACHINE = "machine"
    MOLD = "mold"


class MaintenanceKind(str, enum.Enum):
    PLANNED = "planned"
    UNPLANNED = "unplanned"
    SHORTAGE = "shortage"


class MaintenanceStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    CANCELLED = "cancelled"


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    PRODUCTION_MANAGER = "production_manager"
    PRODUCTION_PLANNER = "production_planner"
    WAREHOUSE_OPERATOR = "warehouse_operator"
    MAINTENANCE_OPERATOR = "maintenance_operator"
    QUALITY_CONTROL = "quality_control"
    PRODUCTION_OPERATOR = "production_operator"
    READ_ONLY = "read_only"


class ImportStatus(str, enum.Enum):
    PENDING = "pending"
    VALIDATED = "validated"
    COMMITTED = "committed"
    REJECTED = "rejected"
