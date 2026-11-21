from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_database_connection() -> None:
    with patch("app.main.database_is_ready", return_value=True):
        response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}
