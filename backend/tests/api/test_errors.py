from __future__ import annotations

import json

import pytest
from fastapi import FastAPI, Query
from fastapi.testclient import TestClient

from app.config import Settings
from app.errors import PROBLEM_JSON, ChartLabError
from app.main import create_app


class _TeapotError(ChartLabError):
    status = 418
    code = "teapot"


def _app_with_probe_routes(settings: Settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/api/_probe/domain")
    def domain_error() -> None:
        raise _TeapotError("short and stout")

    @app.get("/api/_probe/boom")
    def unexpected_error() -> None:
        raise RuntimeError("kaboom")

    @app.get("/api/_probe/validate")
    def validated(n: int = Query(ge=1)) -> int:
        return n

    return app


def test_unknown_route_returns_problem_json(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith(PROBLEM_JSON)
    body = response.json()
    assert body["status"] == 404
    assert body["title"] == "Not Found"
    assert body["code"] == "not_found"
    assert body["instance"] == "/api/does-not-exist"


def test_domain_error_maps_status_and_code(settings: Settings) -> None:
    with TestClient(_app_with_probe_routes(settings)) as client:
        response = client.get("/api/_probe/domain")

    assert response.status_code == 418
    assert response.json()["code"] == "teapot"
    assert response.json()["detail"] == "short and stout"


def test_validation_error_lists_fields(settings: Settings) -> None:
    with TestClient(_app_with_probe_routes(settings)) as client:
        response = client.get("/api/_probe/validate", params={"n": 0})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"][0]["loc"] == ["query", "n"]


def test_unexpected_error_hides_details_and_returns_correlation_id(settings: Settings) -> None:
    with TestClient(_app_with_probe_routes(settings), raise_server_exceptions=False) as client:
        response = client.get("/api/_probe/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["code"] == "internal_error"
    assert "kaboom" not in body["detail"]
    assert len(body["correlation_id"]) == 32


PLAN = {
    "assets": [{"symbol": "AAA"}],
    "use_fx": False,
    "deposits": [{"date": "2026-01-26", "amount": 1010}],
    "end": "2026-02-20",
}
HUGE_INT = "1" + "0" * 400


@pytest.mark.parametrize("number", ["1e308", "-1e308", "NaN", "Infinity", "-Infinity", HUGE_INT])
def test_a_number_beyond_any_range_is_a_validation_error(client: TestClient, number: str) -> None:
    # 1e308 ran to infinities (null in the answer), 10**400 overflowed float() into a 500 (V4-6).
    body = json.dumps(PLAN).replace("1010", number)
    headers = {"content-type": "application/json"}
    r = client.post("/api/planner/market", content=body, headers=headers)
    assert (r.status_code, r.json()["code"]) == (422, "validation_error")
    assert "1e15" in r.json()["detail"]
    params = '{"symbol": "AAA", "id": "sma", "params": {"length": N}}'.replace("N", number)
    r = client.post("/api/indicators/compute", content=params, headers=headers)
    assert (r.status_code, r.json()["code"]) == (422, "validation_error")


@pytest.mark.parametrize("kind", ["Application/JSON", "application/merge-patch+json"])
def test_every_json_type_fastapi_reads_is_checked(client: TestClient, kind: str) -> None:
    # FastAPI parses these as JSON too: the number check must see them (V4).
    body = json.dumps(PLAN).replace("1010", "1e308")
    r = client.post("/api/planner/market", content=body, headers={"content-type": kind})
    assert (r.status_code, r.json()["code"]) == (422, "validation_error")
    assert "1e15" in r.json()["detail"]


def test_a_body_nested_past_the_parsers_limit_is_a_bad_request(client: TestClient) -> None:
    # The number check's json.loads raised RecursionError past it: a 500, not FastAPI's 400 (V4).
    body = "[" * 100_000 + "]" * 100_000
    headers = {"content-type": "application/json"}
    assert client.post("/api/indicators/compute", content=body, headers=headers).status_code == 400


def test_large_numbers_the_screens_send_still_pass(client: TestClient) -> None:
    body = {**PLAN, "deposits": [{"date": "2026-01-26", "amount": 1e12}]}
    assert client.post("/api/planner/market", json=body).status_code == 200
