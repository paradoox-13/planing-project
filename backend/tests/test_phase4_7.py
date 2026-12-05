"""تست‌های فاز ۴ تا ۷: شیفت/نیرو، تعمیرات، ماتریس تعویض، ظرفیت واقعی،
برنامه‌ریزی با ظرفیت محدود، ثبت تولید و گزارش‌ها؛ به‌همراه قفل ردیف موجودی."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.core.db import SessionLocal, engine, get_session
from app.main import app
from app.models import Base
from app.models.enums import ItemType
from app.services.inventory_service import locked_balance_statement

API = "/api/v1"
PERIOD = {"start": "2030-01-07", "end": "2030-01-09"}


@pytest.fixture(scope="module", autouse=True)
def _schema():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client() -> TestClient:
    def _get_session():
        session = SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_session] = _get_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _post(client: TestClient, resource: str, payload: dict) -> dict:
    response = client.post(f"{API}/base-data/{resource}", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _shift(client: TestClient, code: str = "T-SH-DAY", **extra) -> dict:
    payload = {
        "code": code,
        "name": "شیفت تست",
        "start_time": "06:00:00",
        "end_time": "14:00:00",
        "break_minutes": 30,
        "working_days": "0,1,2,3,4,5,6",
        "operators_count": 10,
        **extra,
    }
    return _post(client, "shifts", payload)


def test_balance_statement_uses_row_lock() -> None:
    """ثبت موجودی باید مانده را با FOR UPDATE بخواند تا lost update رخ ندهد."""
    statement = locked_balance_statement(
        location_id=__import__("uuid").uuid4(),
        item_type=ItemType.COMPOUND,
        product_id=None,
        compound_id=__import__("uuid").uuid4(),
    )
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in compiled
    assert "inventory_balances" in compiled


def test_shift_crud_and_overnight_shift(client: TestClient) -> None:
    shift = _shift(client)
    assert shift["working_days"] == "0,1,2,3,4,5,6"
    assert shift["start_time"].startswith("06:00")

    overnight = _shift(
        client,
        code="T-SH-NIGHT",
        name="شیفت شب تست",
        start_time="22:00:00",
        end_time="06:00:00",
        break_minutes=45,
    )
    assert overnight["end_time"].startswith("06:00")

    bad_days = client.post(
        f"{API}/base-data/shifts",
        json={
            "code": "T-SH-BAD",
            "name": "شیفت نامعتبر",
            "start_time": "06:00:00",
            "end_time": "14:00:00",
            "working_days": "9",
        },
    )
    assert bad_days.status_code == 422

    listing = client.get(f"{API}/base-data/shifts", params={"search": "T-SH"})
    assert listing.status_code == 200
    assert listing.json()["total"] >= 2


def test_operator_availability_rules(client: TestClient) -> None:
    shift = _shift(client, code="T-SH-AVL", operators_count=5)
    payload = {
        "work_date": "2030-01-07",
        "shift_id": shift["id"],
        "available_count": 4,
        "absent_count": 1,
    }
    created = _post(client, "operator-availability", payload)
    assert created["shift_id_label"].startswith("T-SH-AVL")

    duplicate = client.post(f"{API}/base-data/operator-availability", json=payload)
    assert duplicate.status_code == 409
    assert "شیفت" in duplicate.json()["detail"]

    too_many = client.post(
        f"{API}/base-data/operator-availability",
        json={**payload, "work_date": "2030-01-08", "available_count": 5, "absent_count": 3},
    )
    assert too_many.status_code == 422
    assert "بیشتر" in too_many.json()["detail"]


def test_maintenance_and_setup_matrix_validation(client: TestClient) -> None:
    line = _post(
        client, "lines", {"code": "T-L4", "name": "خط تست فاز ۴", "line_type": "press"}
    )
    machine = _post(
        client,
        "machines",
        {
            "code": "T-M4",
            "name": "پرس تست فاز ۴",
            "machine_type": "press",
            "line_id": line["id"],
        },
    )
    mold = _post(client, "molds", {"code": "T-MOLD4", "name": "قالب تست", "cavities": 4})

    missing_equipment = client.post(
        f"{API}/base-data/maintenance",
        json={"equipment_type": "machine", "starts_at": "2030-01-07T08:00:00Z"},
    )
    assert missing_equipment.status_code == 422

    mismatched = client.post(
        f"{API}/base-data/maintenance",
        json={
            "equipment_type": "machine",
            "machine_id": machine["id"],
            "mold_id": mold["id"],
            "starts_at": "2030-01-07T08:00:00Z",
            "reason": "خرابی",
        },
    )
    assert mismatched.status_code == 422

    event = _post(
        client,
        "maintenance",
        {
            "equipment_type": "machine",
            "machine_id": machine["id"],
            "kind": "planned",
            "starts_at": "2030-01-07T08:00:00Z",
            "ends_at": "2030-01-07T12:00:00Z",
            "reason": "سرویس دوره‌ای",
        },
    )
    assert event["machine_id_label"].startswith("T-M4")

    invalid_order = client.post(
        f"{API}/base-data/maintenance",
        json={
            "equipment_type": "mold",
            "mold_id": mold["id"],
            "starts_at": "2030-01-07T12:00:00Z",
            "ends_at": "2030-01-07T08:00:00Z",
            "reason": "سرویس",
        },
    )
    assert invalid_order.status_code == 422

    no_target = client.post(
        f"{API}/base-data/setup-matrix",
        json={"setup_type": "mold_change", "setup_minutes": 60},
    )
    assert no_target.status_code == 422

    none_with_time = client.post(
        f"{API}/base-data/setup-matrix",
        json={
            "machine_id": machine["id"],
            "setup_type": "none",
            "setup_minutes": 30,
            "is_default": True,
        },
    )
    assert none_with_time.status_code == 422

    rule = _post(
        client,
        "setup-matrix",
        {
            "machine_id": machine["id"],
            "setup_type": "mold_change",
            "setup_minutes": 75,
            "is_default": True,
        },
    )
    assert rule["setup_minutes"] == 75
    assert rule["machine_id_label"].startswith("T-M4")


def _press_line(client: TestClient, suffix: str) -> dict:
    """یک زنجیره کامل برای ظرفیت و برنامه‌ریزی می‌سازد."""
    shift = _shift(client, code=f"T-SH-{suffix}")
    # الگوهای شیفت تست‌های قبلی خاموش می‌شوند تا ظرفیت فقط با یک الگوی مشخص سنجیده شود.
    others = client.get(
        f"{API}/base-data/shifts", params={"page_size": 200, "is_active": "true"}
    ).json()["items"]
    for row in others:
        if row["id"] != shift["id"]:
            client.patch(f"{API}/base-data/shifts/{row['id']}", json={"is_active": False})
    line = _post(
        client, "lines", {"code": f"T-L5-{suffix}", "name": "خط پرس", "line_type": "press"}
    )
    machine = _post(
        client,
        "machines",
        {
            "code": f"T-M5-{suffix}",
            "name": "پرس",
            "machine_type": "press",
            "line_id": line["id"],
            "performance_factor": 0.95,
            "operators_required": 2,
        },
    )
    product = _post(
        client,
        "products",
        {"code": f"T-P5-{suffix}", "name": "بوش فاز ۵", "item_type": "product", "family": "بوش"},
    )
    mold = _post(
        client, "molds", {"code": f"T-MOLD5-{suffix}", "name": "قالب", "cavities": 4}
    )
    compound = _post(
        client,
        "compounds",
        {"code": f"T-CMP5-{suffix}", "name": "کامپاند فاز ۵", "on_hand_quantity": 0},
    )
    _post(
        client,
        "compatibilities",
        {"mold_id": mold["id"], "machine_id": machine["id"]},
    )
    capability = _post(
        client,
        "capabilities",
        {
            "product_id": product["id"],
            "mold_id": mold["id"],
            "machine_id": machine["id"],
            "compound_id": compound["id"],
            "cavities": 4,
            "cycle_time_seconds": 30,
            "compound_consumption": 0.2,
            "compound_consumption_base": "per_cycle",
            "yield_rate": 0.98,
            "data_status": "verified",
        },
    )
    stage = _post(
        client,
        "stages",
        {
            "code": f"T-ST5-{suffix}",
            "name": "پلیمر",
            "stage_type": "polymer",
            "sequence": 1,
            "default_line_id": line["id"],
        },
    )
    route = _post(
        client,
        "routes",
        {
            "product_id": product["id"],
            "code": f"T-RT5-{suffix}",
            "name": "مسیر تست",
            "operations": [
                {
                    "stage_id": stage["id"],
                    "sequence": 1,
                    "capacity_per_hour": 120,
                    "yield_rate": 0.98,
                }
            ],
        },
    )
    order = _post(
        client,
        "orders",
        {
            "order_code": f"T-ORD5-{suffix}",
            "product_id": product["id"],
            "quantity": 100,
            "order_month": "2030-01-01",
            "order_date": "2030-01-01",
            "due_date": "2030-01-09",
            "priority": "important",
        },
    )
    return {
        "shift": shift,
        "line": line,
        "machine": machine,
        "product": product,
        "mold": mold,
        "compound": compound,
        "capability": capability,
        "stage": stage,
        "route": route,
        "order": order,
    }


def test_actual_capacity_and_maintenance_impact(client: TestClient) -> None:
    chain = _press_line(client, "CAP")
    response = client.get(f"{API}/capacity/actual", params=PERIOD)
    assert response.status_code == 200, response.text
    body = response.json()

    machine_rows = [item for item in body["machines"] if item["code"] == "T-M5-CAP"]
    assert machine_rows, body["machines"]
    machine_row = machine_rows[0]
    assert machine_row["effective_minutes"] > 0
    assert machine_row["products"], "قابلیت تولید باید در ظرفیت دیده شود"
    product_entry = machine_row["products"][0]
    assert product_entry["product_id"] == chain["product"]["id"]
    assert product_entry["capacity_quantity"] > 0
    assert body["period"]["working_days"] == 3

    before = product_entry["capacity_quantity"]

    _post(
        client,
        "maintenance",
        {
            "equipment_type": "machine",
            "machine_id": chain["machine"]["id"],
            "kind": "unplanned",
            "status": "open",
            "starts_at": "2030-01-07T00:00:00Z",
            "ends_at": "2030-01-10T00:00:00Z",
            "reason": "خرابی کامل",
        },
    )
    after_response = client.get(f"{API}/capacity/actual", params=PERIOD)
    after_row = next(
        item for item in after_response.json()["machines"] if item["code"] == "T-M5-CAP"
    )
    assert after_row["maintenance_minutes"] > 0
    assert after_row["effective_minutes"] == 0
    assert after_row["products"][0]["capacity_quantity"] < before


def test_generate_plan_execute_and_report(client: TestClient) -> None:
    chain = _press_line(client, "PLN")

    generated = client.post(
        f"{API}/planning/plans",
        json={
            "period_start": PERIOD["start"],
            "period_end": PERIOD["end"],
            "name": "برنامه تست فاز ۵",
            "order_ids": [chain["order"]["id"]],
        },
    )
    assert generated.status_code == 201, generated.text
    body = generated.json()
    plan = body["plan"]
    assert plan["status"] == "draft"
    assert plan["solver_status"] == "heuristic"
    assert plan["scheduled_count"] >= 1
    operations = body["operations"]
    our_operations = [
        operation for operation in operations if operation["product_id"] == chain["product"]["id"]
    ]
    assert our_operations, operations
    assert our_operations[0]["machine_id"] == chain["machine"]["id"]
    assert our_operations[0]["start_at"].startswith("2030-01-07")
    assert body["summary"]["makespan_hours"] >= 0

    rejected = client.post(
        f"{API}/execution/actuals",
        json={
            "scheduled_operation_id": our_operations[0]["id"],
            "product_id": chain["product"]["id"],
            "started_at": "2030-01-07T06:30:00Z",
            "good_quantity": 100,
        },
    )
    assert rejected.status_code == 409

    approved = client.post(
        f"{API}/planning/plans/{plan['id']}/approve", json={"actor": "برنامه‌ریز تست"}
    )
    assert approved.status_code == 200
    assert approved.json()["plan"]["status"] == "approved"

    released = client.post(f"{API}/planning/plans/{plan['id']}/release")
    assert released.status_code == 200
    assert released.json()["plan"]["status"] == "released"

    warehouse = _post(
        client,
        "locations",
        {
            "code": "T-WH5-PLN",
            "name": "انبار محصول تست",
            "location_type": "product_warehouse",
            "uom": "عدد",
        },
    )
    compound_store = _post(
        client,
        "locations",
        {
            "code": "T-WH5-CMP",
            "name": "انبار کامپاند تست",
            "location_type": "raw_warehouse",
            "uom": "kg",
        },
    )
    client.post(
        f"{API}/inventory/transactions",
        json={
            "transaction_type": "receipt",
            "item_type": "compound",
            "compound_id": chain["compound"]["id"],
            "quantity": 100,
            "to_location_id": compound_store["id"],
        },
    )

    actual = client.post(
        f"{API}/execution/actuals",
        json={
            "scheduled_operation_id": our_operations[0]["id"],
            "product_id": chain["product"]["id"],
            "started_at": "2030-01-07T06:30:00Z",
            "ended_at": "2030-01-07T10:00:00Z",
            "good_quantity": 100,
            "scrap_quantity": 4,
            "compound_used_quantity": 8,
            "compound_from_location_id": compound_store["id"],
            "produced_to_location_id": warehouse["id"],
            "operator_name": "اپراتور تست",
            "scrap_reason": "پلیسه",
        },
    )
    assert actual.status_code == 201, actual.text
    recorded = actual.json()
    assert recorded["operation"]["status"] == "completed"
    assert len(recorded["transactions"]) == 2
    assert recorded["operation"]["produced_quantity"] == 100

    balances = client.get(
        f"{API}/base-data/balances", params={"location_id": warehouse["id"]}
    )
    assert balances.json()["items"][0]["physical_quantity"] == 100

    kpis = client.get(f"{API}/reports/kpis", params=PERIOD)
    assert kpis.status_code == 200, kpis.text
    payload = kpis.json()["kpis"]
    assert payload["produced_quantity"] >= 100
    assert payload["scrap_quantity"] >= 4
    assert 0.0 <= payload["oee"] <= 1.0

    export = client.get(f"{API}/reports/export/plan/{plan['id']}")
    assert export.status_code == 200
    assert export.content[:2] == b"PK"

    summary = client.get(f"{API}/execution/summary")
    assert summary.status_code == 200
    assert summary.json()["produced_quantity"] >= 100

    inspection = client.post(
        f"{API}/execution/inspections",
        json={
            "product_id": chain["product"]["id"],
            "inspected_at": "2030-01-07T11:00:00Z",
            "inspected_quantity": 96,
            "approved_quantity": 92,
            "rejected_quantity": 4,
            "reject_reason": "ابعاد",
        },
    )
    assert inspection.status_code == 201, inspection.text

    jobs = client.get(f"{API}/planning/jobs")
    assert jobs.status_code == 200
    assert any(job["plan_id"] == plan["id"] for job in jobs.json()["items"])


def test_replan_and_compare_preserve_locked_operations(client: TestClient) -> None:
    chain = _press_line(client, "RPL")
    generated = client.post(
        f"{API}/planning/plans",
        json={
            "period_start": PERIOD["start"],
            "period_end": PERIOD["end"],
            "name": "برنامه قابل بازنگری",
            "order_ids": [chain["order"]["id"]],
        },
    )
    assert generated.status_code == 201, generated.text
    plan = generated.json()["plan"]
    operation = generated.json()["operations"][0]

    locked = client.patch(
        f"{API}/execution/operations/{operation['id']}/status",
        json={"status": "in_progress"},
    )
    assert locked.status_code == 200

    replanned = client.post(
        f"{API}/planning/plans/{plan['id']}/replan", json={"notes": "بازنگری تست"}
    )
    assert replanned.status_code == 201, replanned.text
    new_plan = replanned.json()["plan"]
    assert new_plan["id"] != plan["id"]
    assert new_plan["based_on_plan_id"] == plan["id"]
    assert new_plan["version"] == plan["version"] + 1

    preserved = [
        item for item in replanned.json()["operations"] if item["is_locked"] is True
    ]
    assert preserved, "عملیات در حال اجرا باید در نسخه جدید حفظ شود"
    assert preserved[0]["id"] != operation["id"]

    comparison = client.get(
        f"{API}/planning/plans/{new_plan['id']}/compare", params={"other_id": plan["id"]}
    )
    assert comparison.status_code == 200, comparison.text
    assert "products" in comparison.json()


def test_setup_matrix_is_applied_when_machine_changes_product(client: TestClient) -> None:
    chain = _press_line(client, "SET")
    second_product = _post(
        client,
        "products",
        {"code": "T-P5-SET-B", "name": "محصول دوم فاز ۵", "item_type": "product"},
    )
    _post(
        client,
        "capabilities",
        {
            "product_id": second_product["id"],
            "mold_id": chain["mold"]["id"],
            "machine_id": chain["machine"]["id"],
            "compound_id": chain["compound"]["id"],
            "cavities": 4,
            "cycle_time_seconds": 30,
            "compound_consumption": 0.2,
            "compound_consumption_base": "per_cycle",
            "yield_rate": 0.98,
            "data_status": "verified",
        },
    )
    _post(
        client,
        "routes",
        {
            "product_id": second_product["id"],
            "code": "T-RT5-SET-B",
            "name": "مسیر محصول دوم",
            "operations": [
                {"stage_id": chain["stage"]["id"], "sequence": 1, "yield_rate": 0.98}
            ],
        },
    )
    second_order = _post(
        client,
        "orders",
        {
            "order_code": "T-ORD5-SET-B",
            "product_id": second_product["id"],
            "quantity": 20,
            "order_month": "2030-01-01",
            "order_date": "2030-01-01",
            "due_date": "2030-01-09",
            "priority": "normal",
        },
    )
    _post(
        client,
        "setup-matrix",
        {
            "machine_id": chain["machine"]["id"],
            "setup_type": "mold_change",
            "setup_minutes": 45,
            "is_default": True,
        },
    )

    generated = client.post(
        f"{API}/planning/plans",
        json={
            "period_start": PERIOD["start"],
            "period_end": PERIOD["end"],
            "order_ids": [chain["order"]["id"], second_order["id"]],
        },
    )
    assert generated.status_code == 201, generated.text
    body = generated.json()
    machine_operations = [
        operation
        for operation in body["operations"]
        if operation["machine_id"] == chain["machine"]["id"]
    ]
    assert len(machine_operations) == 2, machine_operations
    machine_operations.sort(key=lambda item: item["start_at"])
    assert machine_operations[0]["setup_minutes"] == 0
    assert machine_operations[1]["setup_minutes"] == 45
    assert body["plan"]["setup_count"] >= 1
    assert body["plan"]["total_setup_minutes"] >= 45
