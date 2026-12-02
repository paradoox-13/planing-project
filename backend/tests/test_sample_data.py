"""تست داده نمونه: پوشش همه جدول‌ها و حالت‌ها، تغذیه داشبورد و پاک‌سازی."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.core.db import SessionLocal, engine
from app.demo import seed as sample
from app.models import (
    Base,
    ImportBatch,
    InventoryBalance,
    InventoryLocation,
    InventoryTransaction,
    Machine,
    MaintenanceEvent,
    Mold,
    OperationDependency,
    OperationInput,
    PlanningJob,
    Product,
    ProductionOrder,
    ProductionPlan,
    RouteOperation,
    ScheduledOperation,
    SetupMatrix,
    User,
)
from app.models.enums import OperationStatus, OrderStatus, Priority

ENUM_CHECKS = [
    (InventoryBalance, InventoryBalance.item_type),
    (InventoryLocation, InventoryLocation.location_type),
    (Machine, Machine.status),
    (Mold, Mold.status),
    (ProductionOrder, ProductionOrder.priority),
    (ProductionOrder, ProductionOrder.status),
    (ProductionPlan, ProductionPlan.status),
    (ScheduledOperation, ScheduledOperation.status),
    (PlanningJob, PlanningJob.status),
    (MaintenanceEvent, MaintenanceEvent.kind),
    (MaintenanceEvent, MaintenanceEvent.status),
    (MaintenanceEvent, MaintenanceEvent.equipment_type),
    (InventoryTransaction, InventoryTransaction.transaction_type),
    (SetupMatrix, SetupMatrix.setup_type),
    (OperationDependency, OperationDependency.dependency_type),
    (OperationInput, OperationInput.relation_type),
    (ImportBatch, ImportBatch.status),
    (User, User.role),
    (RouteOperation, RouteOperation.sequence),
]


def _seed_all() -> dict[str, int]:
    Base.metadata.create_all(bind=engine)
    return sample.seed()


def test_sample_data_covers_every_table_and_state() -> None:
    counts = _seed_all()
    try:
        assert counts
        empty = [name for name, count in counts.items() if count == 0]
        assert empty == [], f"جدول‌های بدون داده: {empty}"

        with SessionLocal() as session:
            checks = [item for item in ENUM_CHECKS if item[1].type.__class__.__name__ == "Enum"]
            for _model, column in checks:
                expected = set(column.type.enum_class)
                actual = set(session.scalars(select(column).distinct()).all())
                missing = expected - actual
                assert not missing, f"{column.key} بدون حالت {missing}"

            # همه وضعیت‌های سفارش و اولویت باید موجود باشند.
            assert set(session.scalars(select(ProductionOrder.status).distinct()).all()) == set(
                OrderStatus
            )
            assert set(session.scalars(select(ProductionOrder.priority).distinct()).all()) == set(
                Priority
            )
            assert set(session.scalars(select(ScheduledOperation.status).distinct()).all()) == set(
                OperationStatus
            )
            # داده نمونه باید در جدول‌های خودش علامت‌گذاری شده باشد.
            assert session.scalar(
                select(func.count()).select_from(Product).where(Product.is_demo.is_(True))
            ) > 0
    finally:
        sample.purge()


def test_dashboard_builds_from_sample_data(client: TestClient, monkeypatch) -> None:
    _seed_all()
    try:
        monkeypatch.setattr(settings, "demo_mode", False)
        response = client.get("/api/v1/dashboard/overview")
        assert response.status_code == 200
        body = response.json()

        assert body["data_source"] == "sample"
        assert body["is_demo"] is True
        assert len(body["kpis"]) == 12
        assert body["machines"]["total"] == 21
        assert body["capacity"]["utilization_percent"] > 0
        assert body["oee"]["oee"] > 0
        assert body["oee"]["quality"] > 0
        assert body["product_mix"]
        assert body["line_production"]
        assert any(row["actual"] > 0 for row in body["line_production"])
        assert any(order["produced"] > 0 for order in body["orders"])
        assert len(body["production_trend"]["categories"]) == 7
        assert sum(body["production_trend"]["series"][1]["values"]) > 0
        assert any(cell[2] > 0 for cell in body["utilization_heatmap"]["data"])
        assert body["alerts"]
        assert any(material["days_of_cover"] is not None for material in body["materials"])
    finally:
        sample.purge()


def test_dashboard_in_memory_demo_is_flagged(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "demo_mode", True)
    body = client.get("/api/v1/dashboard/overview").json()
    assert body["data_source"] == "demo"
    assert body["is_demo"] is True


def test_purge_removes_sample_data() -> None:
    counts = _seed_all()
    assert sum(counts.values()) > 0

    removed = sample.purge()
    assert removed > 0

    with SessionLocal() as session:
        for table in Base.metadata.sorted_tables:
            remaining = session.scalar(select(func.count()).select_from(table))
            assert remaining == 0, f"جدول {table.name} پس از پاک‌سازی {remaining} ردیف دارد"
