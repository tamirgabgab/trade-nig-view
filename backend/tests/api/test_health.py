from __future__ import annotations

from fastapi.testclient import TestClient

from app import __version__


def test_health_reports_ok_and_version(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": __version__,
        "offline": True,
        "providers": [{"id": "fixtures", "enabled": True}],
        "attention": 0,
    }


def test_the_status_reads_every_service_and_offline_none_is_a_fault(client: TestClient) -> None:
    body = client.get("/api/status").json()

    services = {s["id"]: s for s in body["services"]}
    assert len(services) == 13
    assert body["attention"] == 0
    assert {k for k, s in services.items() if s["state"] == "off"} == {
        "history",
        "news",
        "calendar",
        "halts",
        "telegram",
        "prices",
    }
    assert services["runs"]["detail"] == "No run is going on"


def test_openapi_schema_is_served_under_api_prefix(client: TestClient) -> None:
    response = client.get("/api/openapi.json")

    assert response.status_code == 200
    assert "/api/health" in response.json()["paths"]
