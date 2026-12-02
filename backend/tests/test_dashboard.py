from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.core.config import settings


def test_health(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["demo_mode"] is True


def test_dashboard_returns_flagged_demo_data(client: TestClient) -> None:
    response = client.get("/api/v1/dashboard/overview")
    assert response.status_code == 200
    body = response.json()

    # داده آزمایشی باید همیشه مشخص باشد.
    assert body["is_demo"] is True
    assert len(body["kpis"]) >= 8
    assert len(body["production_trend"]["categories"]) == len(
        body["production_trend"]["series"][0]["values"]
    )
    assert body["production_trend"]["series"][0]["values"]
    assert body["line_production"]
    assert body["machine_utilization"]
    assert body["inventory"]
    assert body["alerts"]
    assert body["capacity"]["utilization_percent"] >= 0


def test_dashboard_is_deterministic_for_same_period(client: TestClient) -> None:
    params = {"date_from": "2026-11-01", "date_to": "2026-11-07"}
    first = client.get("/api/v1/dashboard/overview", params=params).json()
    second = client.get("/api/v1/dashboard/overview", params=params).json()
    assert first["production_trend"] == second["production_trend"]
    assert first["inventory"] == second["inventory"]


def test_dashboard_respects_line_filter(client: TestClient) -> None:
    today = date.today()
    params = {
        "date_from": (today - timedelta(days=3)).isoformat(),
        "date_to": today.isoformat(),
        "line_code": "POLYMER",
    }
    body = client.get("/api/v1/dashboard/overview", params=params).json()
    assert [row["line_code"] for row in body["line_production"]] == ["POLYMER"]
    assert body["applied_filters"]["line_code"] == "POLYMER"


def test_realtime_mode_without_data_is_empty_not_fake(client: TestClient, monkeypatch) -> None:
    """با خاموش بودن حالت آزمایشی، داشبورد نباید هیچ عدد ساختگی نشان دهد."""
    from app.core.db import engine
    from app.models import Base

    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(settings, "demo_mode", False)

    body = client.get("/api/v1/dashboard/overview").json()
    assert body["is_demo"] is False
    assert body["orders"] == []
    assert body["alerts"] == []
    assert body["machines"]["total"] == 0
    assert all(item["value"] == 0 for item in body["kpis"] if item["key"] in {"open_orders", "overdue_orders"})
