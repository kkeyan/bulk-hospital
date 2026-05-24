def test_health_returns_200(client):
    response = client.get("/health")
    assert response.status_code == 200


def test_health_returns_correct_body(client):
    response = client.get("/health")
    data = response.get_json()
    assert data["status"] == "healthy"
    assert data["service"] == "hospital-bulk-processing-api"
    assert data["database"] == "healthy"


def test_health_reports_db_status(client):
    response = client.get("/health")
    data = response.get_json()
    assert "database" in data


def test_health_503_when_db_unavailable(app):
    from unittest.mock import patch
    from sqlalchemy.exc import OperationalError

    with app.test_client() as c:
        with patch("app.routes.db.session.execute") as mock_exec:
            mock_exec.side_effect = OperationalError(
                "connection refused", params=None, orig=None
            )
            response = c.get("/health")

    assert response.status_code == 503
    data = response.get_json()
    assert data["status"] == "degraded"
    assert data["database"] == "unhealthy"
