"""تست‌های اطلاعات پایه، مسیر تولید، موجودی و ورود اکسل (فاز ۲ و ۳)."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.core.db import SessionLocal, engine, get_session
from app.main import app
from app.models import Base

API = "/api/v1"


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


def _create_product(client: TestClient, code: str, name: str = "محصول تست", **extra) -> dict:
    response = client.post(
        f"{API}/base-data/products",
        json={"code": code, "name": name, "item_type": "product", **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_meta_and_summary(client: TestClient) -> None:
    meta = client.get(f"{API}/base-data/meta")
    assert meta.status_code == 200
    names = {item["name"] for item in meta.json()["resources"]}
    assert {"products", "machines", "capabilities", "routes", "locations"} <= names

    summary = client.get(f"{API}/base-data/summary")
    assert summary.status_code == 200
    assert any(item["name"] == "products" for item in summary.json()["items"])


def test_product_crud_flow(client: TestClient) -> None:
    created = _create_product(client, "T-PROD-001", "بوش تست", family="بوش")
    assert created["code"] == "T-PROD-001"

    duplicate = client.post(
        f"{API}/base-data/products", json={"code": "T-PROD-001", "name": "تکراری"}
    )
    assert duplicate.status_code == 409
    assert "قبل" in duplicate.json()["detail"]

    listing = client.get(f"{API}/base-data/products", params={"search": "T-PROD"})
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["total"] >= 1
    assert payload["items"][0]["id"] == created["id"]

    updated = client.patch(
        f"{API}/base-data/products/{created['id']}", json={"name": "بوش ویرایش‌شده"}
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "بوش ویرایش‌شده"

    deleted = client.delete(f"{API}/base-data/products/{created['id']}")
    assert deleted.status_code == 200
    assert client.get(f"{API}/base-data/products/{created['id']}").status_code == 404

    listing_after = client.get(f"{API}/base-data/products", params={"search": "T-PROD-001"})
    assert listing_after.json()["total"] == 0


def test_invalid_payload_is_rejected(client: TestClient) -> None:
    response = client.post(f"{API}/base-data/products", json={"code": "X-1"})
    assert response.status_code == 422
    assert "name" in response.json()["detail"]

    unknown_field = client.post(
        f"{API}/base-data/products",
        json={"code": "X-2", "name": "نام", "unknown": 1},
    )
    assert unknown_field.status_code == 422


def _seed_press_setup(client: TestClient, suffix: str) -> tuple[dict, dict, dict, dict]:
    product = _create_product(client, f"T-CAP-P-{suffix}")
    line = client.post(
        f"{API}/base-data/lines",
        json={"code": f"T-LINE-{suffix}", "name": "خط تست", "line_type": "press"},
    )
    assert line.status_code == 201, line.text
    machine = client.post(
        f"{API}/base-data/machines",
        json={
            "code": f"T-M-{suffix}",
            "name": "پرس تست",
            "machine_type": "press",
            "line_id": line.json()["id"],
        },
    )
    assert machine.status_code == 201, machine.text
    mold = client.post(
        f"{API}/base-data/molds",
        json={"code": f"T-MOLD-{suffix}", "name": "قالب تست", "cavities": 4},
    )
    assert mold.status_code == 201, mold.text
    return product, line.json(), machine.json(), mold.json()


def test_capability_requires_compatibility(client: TestClient) -> None:
    product, _line, machine, mold = _seed_press_setup(client, "001")

    payload = {
        "product_id": product["id"],
        "mold_id": mold["id"],
        "machine_id": machine["id"],
        "cavities": 4,
        "cycle_time_seconds": 38.5,
    }
    rejected = client.post(f"{API}/base-data/capabilities", json=payload)
    assert rejected.status_code == 422
    assert "سازگار نیست" in rejected.json()["detail"]

    compatibility = client.post(
        f"{API}/base-data/compatibilities",
        json={"mold_id": mold["id"], "machine_id": machine["id"]},
    )
    assert compatibility.status_code == 201, compatibility.text

    too_many_cavities = client.post(
        f"{API}/base-data/capabilities", json={**payload, "cavities": 8}
    )
    assert too_many_cavities.status_code == 422
    assert "بیشتر" in too_many_cavities.json()["detail"]

    accepted = client.post(f"{API}/base-data/capabilities", json=payload)
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["data_status"] == "unverified"
    assert accepted.json()["product_id_label"].startswith("T-CAP-P-001")


def test_route_graph_and_operations(client: TestClient) -> None:
    product = _create_product(client, "T-ROUTE-P-001")
    stage_a = client.post(
        f"{API}/base-data/stages",
        json={"code": "T-ST-A", "name": "فلز", "stage_type": "metal", "sequence": 1},
    ).json()
    stage_b = client.post(
        f"{API}/base-data/stages",
        json={"code": "T-ST-B", "name": "پلیمر", "stage_type": "polymer", "sequence": 2},
    ).json()

    route = client.post(
        f"{API}/base-data/routes",
        json={
            "product_id": product["id"],
            "code": "T-RT-001",
            "name": "مسیر تست",
            "operations": [
                {"stage_id": stage_a["id"], "sequence": 1},
                {"stage_id": stage_b["id"], "sequence": 2},
            ],
        },
    )
    assert route.status_code == 201, route.text
    body = route.json()
    assert len(body["operations"]) == 2
    assert len(body["graph"]["nodes"]) == 2
    assert len(body["graph"]["edges"]) == 1
    assert body["graph"]["edges"][0]["explicit"] is False

    operations = body["operations"]
    first, second = operations[0], operations[1]

    dependency = client.post(
        f"{API}/base-data/operation-dependencies",
        json={
            "operation_id": second["id"],
            "depends_on_operation_id": first["id"],
            "transfer_minutes": 15,
        },
    )
    assert dependency.status_code == 201, dependency.text

    graph = client.get(f"{API}/base-data/routes/{body['id']}/graph")
    assert graph.status_code == 200
    assert graph.json()["edges"][0]["explicit"] is True
    assert graph.json()["edges"][0]["transfer_minutes"] == 15

    operation_input = client.post(
        f"{API}/base-data/inputs",
        json={
            "operation_id": first["id"],
            "input_product_id": product["id"],
            "quantity_per_unit": 1,
        },
    )
    assert operation_input.status_code == 201, operation_input.text

    invalid_input = client.post(
        f"{API}/base-data/inputs",
        json={"operation_id": first["id"], "quantity_per_unit": 1},
    )
    assert invalid_input.status_code == 422


def test_inventory_transactions_and_wip(client: TestClient) -> None:
    location = client.post(
        f"{API}/base-data/locations",
        json={
            "code": "T-WH-001",
            "name": "انبار تست",
            "location_type": "raw_warehouse",
            "capacity_quantity": 1000,
            "uom": "kg",
        },
    )
    assert location.status_code == 201, location.text
    location_id = location.json()["id"]

    compound = client.post(
        f"{API}/base-data/compounds", json={"code": "T-CMP-001", "name": "کامپاند تست"}
    )
    assert compound.status_code == 201, compound.text
    compound_id = compound.json()["id"]

    receipt = client.post(
        f"{API}/inventory/transactions",
        json={
            "transaction_type": "receipt",
            "item_type": "compound",
            "compound_id": compound_id,
            "quantity": 500,
            "to_location_id": location_id,
        },
    )
    assert receipt.status_code == 201, receipt.text

    balances = client.get(f"{API}/base-data/balances", params={"location_id": location_id})
    assert balances.status_code == 200
    assert balances.json()["items"][0]["physical_quantity"] == 500

    issue_too_much = client.post(
        f"{API}/inventory/transactions",
        json={
            "transaction_type": "issue",
            "item_type": "compound",
            "compound_id": compound_id,
            "quantity": 900,
            "from_location_id": location_id,
        },
    )
    assert issue_too_much.status_code == 409

    issue = client.post(
        f"{API}/inventory/transactions",
        json={
            "transaction_type": "issue",
            "item_type": "compound",
            "compound_id": compound_id,
            "quantity": 200,
            "from_location_id": location_id,
        },
    )
    assert issue.status_code == 201, issue.text

    balances = client.get(f"{API}/base-data/balances", params={"location_id": location_id})
    assert balances.json()["items"][0]["physical_quantity"] == 300

    summary = client.get(f"{API}/inventory/summary")
    assert summary.status_code == 200
    assert summary.json()["balances"] >= 1


def test_system_mode_reports_data_source(client: TestClient) -> None:
    mode = client.get(f"{API}/system/mode")
    assert mode.status_code == 200
    payload = mode.json()
    assert payload["data_source"] in {"empty", "live", "sample", "mixed"}
    assert payload["real_rows"] >= 1


def test_import_preview_and_commit(client: TestClient) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["کد", "نام", "خانواده", "نوع قلم", "واحد"])
    sheet.append(["T-IMP-001", "محصول اکسل", "بوش", "product", "عدد"])
    sheet.append(["T-IMP-002", "محصول اکسل دو", "واشر", "product", "عدد"])
    sheet.append(["", "ردیف بدون کد", "", "", ""])
    buffer = io.BytesIO()
    workbook.save(buffer)

    files = {
        "file": (
            "products.xlsx",
            buffer.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    }

    preview = client.post(f"{API}/imports/products/preview", files=files)
    assert preview.status_code == 200, preview.text
    report = preview.json()
    assert report["total_rows"] == 3
    assert report["accepted"] == 2
    assert report["rejected"] == 1

    commit = client.post(f"{API}/imports/products/commit", files=files)
    assert commit.status_code == 200, commit.text
    assert commit.json()["accepted"] == 2
    assert commit.json()["batch_id"]

    listing = client.get(f"{API}/base-data/products", params={"search": "T-IMP"})
    assert listing.json()["total"] == 2

    template = client.get(f"{API}/imports/templates/products")
    assert template.status_code == 200
    assert template.content[:2] == b"PK"

    batches = client.get(f"{API}/imports/batches")
    assert batches.status_code == 200
    assert len(batches.json()["items"]) >= 1
