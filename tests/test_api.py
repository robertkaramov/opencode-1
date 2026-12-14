"""API and dashboard endpoint tests."""

from __future__ import annotations

from conftest import FakeCollector, login

from app import create_app


def test_system_snapshot_returns_json(client):
    response = client.get("/api/v1/system")

    assert response.status_code == 200
    assert response.is_json

    payload = response.get_json()
    assert payload["platform"] == "macos"
    assert payload["hostname"] == "test-host"
    assert payload["cpu"]["percent"] == 42.5
    assert payload["cpu"]["load_average"] == [1.25, 1.5, 1.75]
    assert payload["memory"]["total_bytes"] == 16 * 1024**3
    assert payload["disk"]["partitions"][0]["mount_point"] == "/"
    assert len(payload["processes"]) == 10


def test_snapshot_datetime_is_serialized_as_iso8601(client):
    payload = client.get("/api/v1/system").get_json()

    assert payload["collected_at"] == "2026-01-01T12:00:00+00:00"


def test_health_endpoint(client):
    client.get("/api/v1/system")
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "ok"
    assert payload["platform"] == "macos"
    assert payload["last_error"] is None


def test_dashboard_page_renders(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    body = response.get_data(as_text=True)
    assert "System Monitor" in body
    assert "Топ процессов" in body
    assert "refreshIntervalMs: 2000" in body


def test_api_returns_json_error_when_collection_fails():
    app = create_app(
        "testing", collector=FakeCollector(error=RuntimeError("collector exploded"))
    )
    test_client = app.test_client()
    assert login(test_client).status_code == 302
    response = test_client.get("/api/v1/system")

    assert response.status_code == 503
    assert response.is_json
    assert "collector exploded" in response.get_json()["message"]


def test_health_returns_503_until_first_snapshot_is_collected(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.is_json


def test_api_requires_authentication(anonymous_client):
    response = anonymous_client.get("/api/v1/system")

    assert response.status_code == 401
    assert response.is_json
    assert "авторизация" in response.get_json()["message"].lower()


def test_dashboard_redirects_anonymous_user_to_login(anonymous_client):
    response = anonymous_client.get("/")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    assert "next=%2F" in response.headers["Location"]
