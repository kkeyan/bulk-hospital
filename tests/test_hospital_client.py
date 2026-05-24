from unittest.mock import MagicMock, patch

import pytest
import requests

from app.services import hospital_client

BASE_HOSPITAL = {
    "id": 1,
    "name": "Test Hospital",
    "address": "123 St",
    "phone": None,
    "creation_batch_id": "batch-123",
    "active": False,
    "created_at": "2025-01-01T00:00:00Z",
}


def _mock_response(json_data=None, status_code=200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data or BASE_HOSPITAL
    resp.text = "error body"
    if status_code >= 400:
        resp.raise_for_status.side_effect = requests.exceptions.HTTPError(
            response=resp
        )
    return resp


def test_create_hospital_excludes_phone_when_none(app):
    mock_resp = _mock_response()
    with app.app_context():
        with patch(
            "app.services.hospital_client.requests.request", return_value=mock_resp
        ) as mock_req:
            hospital_client.create_hospital("Test Hospital", "123 St", None, "batch-1")

    payload = mock_req.call_args.kwargs["json"]
    assert "phone" not in payload
    assert payload["name"] == "Test Hospital"
    assert payload["address"] == "123 St"
    assert payload["creation_batch_id"] == "batch-1"


def test_create_hospital_includes_phone_when_provided(app):
    mock_resp = _mock_response()
    with app.app_context():
        with patch(
            "app.services.hospital_client.requests.request", return_value=mock_resp
        ) as mock_req:
            hospital_client.create_hospital(
                "Test Hospital", "123 St", "555-9999", "batch-1"
            )

    payload = mock_req.call_args.kwargs["json"]
    assert payload["phone"] == "555-9999"


def test_create_hospital_posts_to_correct_endpoint(app):
    mock_resp = _mock_response()
    with app.app_context():
        base = app.config["HOSPITAL_API_BASE_URL"]
        with patch(
            "app.services.hospital_client.requests.request", return_value=mock_resp
        ) as mock_req:
            hospital_client.create_hospital("Test", "Addr", None, "b-1")

    method, url = mock_req.call_args.args
    assert method == "POST"
    assert url == f"{base}/hospitals/"


def test_create_hospital_raises_on_http_error(app):
    mock_resp = _mock_response(status_code=422)
    with app.app_context():
        with patch(
            "app.services.hospital_client.requests.request", return_value=mock_resp
        ):
            with pytest.raises(requests.exceptions.HTTPError):
                hospital_client.create_hospital("Test", "Addr", None, "b-1")


def test_activate_batch_calls_patch_on_correct_url(app):
    mock_resp = _mock_response(json_data={})
    with app.app_context():
        base = app.config["HOSPITAL_API_BASE_URL"]
        with patch(
            "app.services.hospital_client.requests.request", return_value=mock_resp
        ) as mock_req:
            hospital_client.activate_batch("my-batch-id")

    method, url = mock_req.call_args.args
    assert method == "PATCH"
    assert url == f"{base}/hospitals/batch/my-batch-id/activate"


def test_activate_batch_raises_on_http_error(app):
    mock_resp = _mock_response(status_code=500)
    with app.app_context():
        with patch(
            "app.services.hospital_client.requests.request", return_value=mock_resp
        ):
            with pytest.raises(requests.exceptions.HTTPError):
                hospital_client.activate_batch("my-batch-id")


def test_retries_on_connection_error_then_succeeds(app):
    mock_resp = _mock_response()
    with app.app_context():
        with patch(
            "app.services.hospital_client.requests.request"
        ) as mock_req, patch("app.services.hospital_client.time.sleep") as mock_sleep:
            mock_req.side_effect = [
                requests.exceptions.ConnectionError("fail 1"),
                requests.exceptions.ConnectionError("fail 2"),
                mock_resp,
            ]
            result = hospital_client.create_hospital("Test", "Addr", None, "b-1")

    assert mock_req.call_count == 3
    assert mock_sleep.call_count == 2
    assert result["id"] == 1


def test_retries_on_timeout_then_succeeds(app):
    mock_resp = _mock_response()
    with app.app_context():
        with patch(
            "app.services.hospital_client.requests.request"
        ) as mock_req, patch("app.services.hospital_client.time.sleep"):
            mock_req.side_effect = [
                requests.exceptions.Timeout("timeout"),
                mock_resp,
            ]
            result = hospital_client.create_hospital("Test", "Addr", None, "b-1")

    assert mock_req.call_count == 2
    assert result["id"] == 1


def test_raises_after_all_retries_exhausted(app):
    with app.app_context():
        max_attempts = app.config["MAX_RETRY_ATTEMPTS"]
        with patch(
            "app.services.hospital_client.requests.request"
        ) as mock_req, patch("app.services.hospital_client.time.sleep"):
            mock_req.side_effect = requests.exceptions.ConnectionError("always fails")

            with pytest.raises(requests.exceptions.ConnectionError):
                hospital_client.create_hospital("Test", "Addr", None, "b-1")

    assert mock_req.call_count == max_attempts


def test_http_error_response_is_not_retried(app):
    mock_resp = _mock_response(status_code=500)
    with app.app_context():
        with patch(
            "app.services.hospital_client.requests.request", return_value=mock_resp
        ) as mock_req, patch("app.services.hospital_client.time.sleep") as mock_sleep:
            with pytest.raises(requests.exceptions.HTTPError):
                hospital_client.create_hospital("Test", "Addr", None, "b-1")

    assert mock_req.call_count == 1
    mock_sleep.assert_not_called()


def test_success_on_first_attempt_does_not_sleep(app):
    mock_resp = _mock_response()
    with app.app_context():
        with patch(
            "app.services.hospital_client.requests.request", return_value=mock_resp
        ), patch("app.services.hospital_client.time.sleep") as mock_sleep:
            hospital_client.create_hospital("Test", "Addr", None, "b-1")

    mock_sleep.assert_not_called()
