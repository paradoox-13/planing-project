"""تست‌های تکمیلی: شیفت مخصوص خط، شبیه‌سازی سناریو، توزیع CP-SAT و جابه‌جایی دستی."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal, engine, get_session
from app.main import app
from app.models import Base

API = "/api/v1"
PERIOD = {"start": "2031-01-06", "end": "2031-01-08"}  # دوشنبه تا چهارشنبه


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


def _deactivate_shifts(client: TestClient, keep: list[str] | None = None) -> None:
    keep = keep or []
    rows = client.get(
        f"{API}/base-data/shifts", params={"page_size": 200, "is_active": "true"}
    ).json()["items"]
    for row in rows:
        if row["id"] not in keep:
            client.patch(f"{API}/base-data/shifts/{row['id']}", json={"is_active": False})


def _line_with_machine(client: TestClient, suffix: str) -> tuple[dict, dict]:
    line = _post(
        client,
        "lines",
        {"code": f"T-L8-{suffix}", "name": f"خط {suffix}", "line_type": "press"},
    )
    machine = _post(
        client,
        "machines",
        {
            "code": f"T-M8-{suffix}",
            "name": f"پرس {suffix}",
            "machine_type": "press",
            "line_id": line["id"],
            "operators_required": 1,
        },
    )
    return line, machine


def test_shift_belongs_to_line_and_capacity_is_per_line(client: TestClient) -> None:
    line_a, machine_a = _line_with_machine(client, "A")
    line_b, machine_b = _line_with_machine(client, "B")

    shift = _post(
        client,
        "shifts",
        {
            "code": "T-SH8-A",
            "name": "شیفت خط A",
            "line_id": line_a["id"],
            "start_time": "06:00:00",
            "end_time": "14:00:00",
            "break_minutes": 30,
            "working_days": "0,1,2,3,4,5,6",
            "operators_count": 10,
        },
    )
    assert shift["line_id"] == line_a["id"]
    assert shift["line_id_label"].startswith("T-L8-A")
    _deactivate_shifts(client, keep=[shift["id"]])

    body = client.get(f"{API}/capacity/actual", params=PERIOD).json()
    rows = {item["code"]: item for item in body["machines"]}
    assert rows["T-M8-A"]["calendar_minutes"] == 3 * 450
    assert rows["T-M8-B"]["calendar_minutes"] == 0
    assert any("T-L8-B" in note for note in body["summary"]["notes"])

    global_shift = _post(
        client,
        "shifts",
        {
            "code": "T-SH8-ALL",
            "name": "شیفت مشترک",
            "start_time": "16:00:00",
            "end_time": "18:00:00",
            "break_minutes": 0,
            "working_days": "0,1,2,3,4,5,6",
            "operators_count": 10,
        },
    )
    assert global_shift["line_id"] is None
    body = client.get(f"{API}/capacity/actual", params=PERIOD).json()
    rows = {item["code"]: item for item in body["machines"]}
    assert rows["T-M8-A"]["calendar_minutes"] == 3 * (450 + 120)
    assert rows["T-M8-B"]["calendar_minutes"] == 3 * 120
    calendar_codes = {
        entry["line_code"]: entry
        for entry in body["parameters"]["line_calendars"]
        if entry["line_code"]
    }
    assert calendar_codes["T-L8-A"]["minutes"] == 3 * 570


def _press_chain(client: TestClient, suffix: str, line: dict | None = None) -> dict:
    line = line or _line_with_machine(client, suffix)[0]
    machine = _post(
        client,
        "machines",
        {
            "code": f"T-MX8-{suffix}",
            "name": f"پرس {suffix}",
            "machine_type": "press",
            "line_id": line["id"],
            "performance_factor": 1,
            "operators_required": 1,
        },
    )
    product = _post(
        client,
        "products",
        {"code": f"T-PX8-{suffix}", "name": f"محصول {suffix}", "item_type": "product"},
    )
    mold = _post(
        client, "molds", {"code": f"T-MD8-{suffix}", "name": "قالب", "cavities": 4}
    )
    compound = _post(
        client,
        "compounds",
        {"code": f"T-CX8-{suffix}", "name": "کامپاند", "on_hand_quantity": 0},
    )
    _post(client, "compatibilities", {"mold_id": mold["id"], "machine_id": machine["id"]})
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
            "code": f"T-ST8-{suffix}",
            "name": "پلیمر",
            "stage_type": "polymer",
            "sequence": 1,
            "default_line_id": line["id"],
        },
    )
    _post(
        client,
        "routes",
        {
            "product_id": product["id"],
            "code": f"T-RT8-{suffix}",
            "name": "مسیر",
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
            "order_code": f"T-OR8-{suffix}",
            "product_id": product["id"],
            "quantity": 100,
            "order_month": "2031-01-01",
            "order_date": "2031-01-01",
            "due_date": "2031-01-08",
            "priority": "important",
        },
    )
    return {
        "line": line,
        "machine": machine,
        "product": product,
        "mold": mold,
        "compound": compound,
        "capability": capability,
        "stage": stage,
        "order": order,
    }


def _base_shift(client: TestClient, line: dict | None = None, code: str = "T-SH8-BASE") -> dict:
    shift = _post(
        client,
        "shifts",
        {
            "code": code,
            "name": "شیفت پایه",
            "line_id": line["id"] if line else None,
            "start_time": "06:00:00",
            "end_time": "14:00:00",
            "break_minutes": 0,
            "working_days": "0,1,2,3,4,5,6",
            "operators_count": 10,
        },
    )
    _deactivate_shifts(client, keep=[shift["id"]])
    return shift


def test_capacity_scenario_scales_output(client: TestClient) -> None:
    chain = _press_chain(client, "SCN")
    _base_shift(client, chain["line"], code="T-SH8-SCN")

    base = client.get(f"{API}/capacity/actual", params=PERIOD).json()
    assert base["product_capacity"], base["summary"]

    response = client.post(
        f"{API}/capacity/scenario",
        json={**PERIOD, "efficiency_factor": 1.5, "extra_shift_hours_per_day": 2},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["scenario"]["total_quantity"] > body["base"]["total_quantity"]
    assert body["delta"]["percent"] > 0
    assert body["scenario"]["available_hours"] > body["base"]["available_hours"]
    assert body["products"][0]["scenario_quantity"] > body["products"][0]["base_quantity"]

    neutral = client.post(f"{API}/capacity/scenario", json={**PERIOD})
    assert neutral.status_code == 200
    assert neutral.json()["delta"]["total_quantity"] == 0
    assert neutral.json()["scenario"]["total_quantity"] == sum(
        item["capacity_quantity"] for item in base["product_capacity"]
    )

    invalid = client.post(
        f"{API}/capacity/scenario", json={**PERIOD, "efficiency_factor": 9}
    )
    assert invalid.status_code == 422


def test_cp_sat_balances_orders_between_lines(client: TestClient) -> None:
    first = _press_chain(client, "BL1")
    second = _press_chain(client, "BL2")
    _base_shift(client, code="T-SH8-BL")

    response = client.post(f"{API}/capacity/balance", json={**PERIOD, "time_limit_seconds": 5})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["solver_status"] in {"optimal", "feasible"}, body
    codes = {item["order_code"] for item in body["assignments"]}
    assert {"T-OR8-BL1", "T-OR8-BL2"} <= codes
    line_codes = {item["line_code"] for item in body["assignments"]}
    assert len(line_codes) >= 1
    our_assignments = [
        assignment
        for assignment in body["assignments"]
        if assignment["order_code"] in {"T-OR8-BL1", "T-OR8-BL2"}
    ]
    assert len(our_assignments) == 2
    for assignment in our_assignments:
        assert assignment["line_id"] in {first["line"]["id"], second["line"]["id"]}


def test_manual_operation_move_validates_shift_and_conflicts(client: TestClient) -> None:
    chain = _press_chain(client, "MOV")
    _base_shift(client, chain["line"], code="T-SH8-MOV")

    second_order = _post(
        client,
        "orders",
        {
            "order_code": "T-OR8-MOV-2",
            "product_id": chain["product"]["id"],
            "quantity": 50,
            "order_month": "2031-01-01",
            "order_date": "2031-01-01",
            "due_date": "2031-01-08",
            "priority": "normal",
        },
    )

    generated = client.post(
        f"{API}/planning/plans",
        json={
            "period_start": PERIOD["start"],
            "period_end": PERIOD["end"],
            "name": "برنامه جابه‌جایی دستی",
            "order_ids": [chain["order"]["id"], second_order["id"]],
        },
    )
    assert generated.status_code == 201, generated.text
    body = generated.json()
    plan = body["plan"]
    operations = sorted(
        (item for item in body["operations"] if item["machine_id"] == chain["machine"]["id"]),
        key=lambda item: item["start_at"],
    )
    assert len(operations) == 2, operations
    first, second = operations

    new_start = datetime.fromisoformat(first["start_at"]) + timedelta(minutes=60)
    moved = client.patch(
        f"{API}/planning/plans/{plan['id']}/operations/{first['id']}",
        json={"start_at": new_start.isoformat()},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["start_at"].startswith(new_start.strftime("%Y-%m-%dT%H:%M"))

    conflict = client.patch(
        f"{API}/planning/plans/{plan['id']}/operations/{first['id']}",
        json={"start_at": second["start_at"]},
    )
    assert conflict.status_code == 409
    assert "دستگاه" in conflict.json()["detail"]

    outside = client.patch(
        f"{API}/planning/plans/{plan['id']}/operations/{first['id']}",
        json={"start_at": "2031-01-06T22:00:00Z"},
    )
    assert outside.status_code == 422
    assert "شیفت" in outside.json()["detail"]
