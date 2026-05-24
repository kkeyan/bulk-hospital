import io
from unittest.mock import patch

import pytest
import requests as req_lib

VALID_CSV_TWO_ROWS = (
    b"name,address,phone\n"
    b"General Hospital,123 Main St,555-1234\n"
    b"City Clinic,456 Oak Ave,\n"
)

VALID_CSV_NO_PHONE_HEADER = b"name,address\nGeneral Hospital,123 Main St\n"

HOSPITAL_RESPONSE_1 = {
    "id": 101,
    "name": "General Hospital",
    "address": "123 Main St",
    "phone": "555-1234",
    "creation_batch_id": "some-uuid",
    "active": False,
    "created_at": "2025-01-01T00:00:00Z",
}

HOSPITAL_RESPONSE_2 = {
    "id": 102,
    "name": "City Clinic",
    "address": "456 Oak Ave",
    "phone": None,
    "creation_batch_id": "some-uuid",
    "active": False,
    "created_at": "2025-01-01T00:00:00Z",
}


def _upload(client, content, filename="hospitals.csv", field="file"):
    data = {field: (io.BytesIO(content), filename)}
    return client.post(
        "/hospitals/bulk",
        content_type="multipart/form-data",
        data=data,
    )


def test_valid_csv_upload_returns_200(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = [HOSPITAL_RESPONSE_1, HOSPITAL_RESPONSE_2]
        mock_activate.return_value = {}

        response = _upload(client, VALID_CSV_TWO_ROWS)

    assert response.status_code == 200


def test_valid_csv_upload_response_body(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = [HOSPITAL_RESPONSE_1, HOSPITAL_RESPONSE_2]
        mock_activate.return_value = {}

        response = _upload(client, VALID_CSV_TWO_ROWS)

    data = response.get_json()
    assert data["total_hospitals"] == 2
    assert data["processed_hospitals"] == 2
    assert data["failed_hospitals"] == 0
    assert data["batch_activated"] is True
    assert len(data["hospitals"]) == 2
    assert "batch_id" in data
    assert "processing_time_seconds" in data
    hospital_ids = {h["hospital_id"] for h in data["hospitals"]}
    assert hospital_ids == {101, 102}
    assert all(h["status"] == "created_and_activated" for h in data["hospitals"])


def test_valid_csv_without_phone_header(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.return_value = HOSPITAL_RESPONSE_1
        mock_activate.return_value = {}

        response = _upload(client, VALID_CSV_NO_PHONE_HEADER)

    assert response.status_code == 200
    data = response.get_json()
    assert data["total_hospitals"] == 1


def test_batch_result_stored_in_db(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = [HOSPITAL_RESPONSE_1, HOSPITAL_RESPONSE_2]
        mock_activate.return_value = {}

        post_response = _upload(client, VALID_CSV_TWO_ROWS)

    batch_id = post_response.get_json()["batch_id"]
    get_response = client.get(f"/hospitals/bulk/{batch_id}")
    assert get_response.status_code == 200
    data = get_response.get_json()
    assert data["batch_id"] == batch_id
    assert data["total_hospitals"] == 2


def test_get_nonexistent_batch_returns_404(client):
    response = client.get("/hospitals/bulk/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_missing_file_returns_400(client):
    response = client.post(
        "/hospitals/bulk",
        content_type="multipart/form-data",
        data={},
    )
    assert response.status_code == 400
    data = response.get_json()
    assert "error" in data


def test_invalid_extension_returns_400(client):
    response = _upload(client, b"name,address\nHospital A,Addr A", filename="data.txt")
    assert response.status_code == 400
    data = response.get_json()
    assert "error" in data


def test_missing_name_header_returns_400(client):
    csv_content = b"address,phone\n123 Main St,555-1234\n"
    response = _upload(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert "name" in data["error"]


def test_missing_address_header_returns_400(client):
    csv_content = b"name,phone\nGeneral Hospital,555-1234\n"
    response = _upload(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert "address" in data["error"]


def test_too_many_rows_returns_413(client):
    rows = "\n".join(
        f"Hospital {i},Address {i},555-{i:04d}" for i in range(1, 22)
    )
    csv_content = f"name,address,phone\n{rows}\n".encode()
    response = _upload(client, csv_content)
    assert response.status_code == 413


def test_empty_name_returns_400(client):
    csv_content = b"name,address,phone\n,123 Main St,555-1234\n"
    response = _upload(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert "name" in data["error"].lower()


def test_empty_address_returns_400(client):
    csv_content = b"name,address,phone\nGeneral Hospital,,555-1234\n"
    response = _upload(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert "address" in data["error"].lower()


def test_empty_phone_is_allowed(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.return_value = HOSPITAL_RESPONSE_2
        mock_activate.return_value = {}

        csv_content = b"name,address,phone\nCity Clinic,456 Oak Ave,\n"
        response = _upload(client, csv_content)

    assert response.status_code == 200


def test_external_api_failure_all_rows_returns_502(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create:
        mock_create.side_effect = req_lib.exceptions.ConnectionError(
            "Connection refused"
        )

        response = _upload(client, VALID_CSV_TWO_ROWS)

    assert response.status_code == 502
    data = response.get_json()
    assert data["failed_hospitals"] == 2
    assert data["processed_hospitals"] == 0
    assert data["batch_activated"] is False


def test_external_api_partial_failure(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create:
        mock_create.side_effect = [
            HOSPITAL_RESPONSE_1,
            req_lib.exceptions.ConnectionError("timeout"),
        ]

        response = _upload(client, VALID_CSV_TWO_ROWS)

    assert response.status_code == 200
    data = response.get_json()
    assert data["processed_hospitals"] == 1
    assert data["failed_hospitals"] == 1
    assert data["batch_activated"] is False
    statuses = {h["status"] for h in data["hospitals"]}
    assert "created" in statuses
    assert "failed" in statuses


def test_batch_activation_failure(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.return_value = HOSPITAL_RESPONSE_1
        mock_activate.side_effect = req_lib.exceptions.HTTPError(
            response=type("R", (), {"status_code": 500, "text": "Server Error", "json": lambda self: {}})()
        )

        csv_content = b"name,address\nGeneral Hospital,123 Main St\n"
        response = _upload(client, csv_content)

    assert response.status_code == 200
    data = response.get_json()
    assert data["batch_activated"] is False
    assert data["hospitals"][0]["status"] == "activation_failed"
    assert "error" in data["hospitals"][0]


def test_options_preflight_returns_204(client):
    response = client.options("/hospitals/bulk")
    assert response.status_code == 204


def test_exactly_20_rows_accepted(client):
    rows = "\n".join(f"Hospital {i},Address {i},555-{i:04d}" for i in range(1, 21))
    csv_content = f"name,address,phone\n{rows}\n".encode()

    responses = [
        {"id": i, "name": f"Hospital {i}", "address": f"Address {i}", "phone": None,
         "creation_batch_id": "x", "active": False, "created_at": "2025-01-01T00:00:00Z"}
        for i in range(1, 21)
    ]

    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = responses
        mock_activate.return_value = {}

        response = _upload(client, csv_content)

    assert response.status_code == 200
    data = response.get_json()
    assert data["total_hospitals"] == 20
    assert data["failed_hospitals"] == 0


def test_headers_only_csv_returns_400(client):
    csv_content = b"name,address,phone\n"
    response = _upload(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert "error" in data


def test_empty_csv_file_returns_400(client):
    response = _upload(client, b"")
    assert response.status_code == 400
    data = response.get_json()
    assert "error" in data


def test_wrong_field_name_returns_400(client):
    data = {"csv": (io.BytesIO(VALID_CSV_TWO_ROWS), "hospitals.csv")}
    response = client.post(
        "/hospitals/bulk",
        content_type="multipart/form-data",
        data=data,
    )
    assert response.status_code == 400


def test_batch_id_is_valid_uuid(client):
    import re

    uuid_pattern = re.compile(
        r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    )

    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = [HOSPITAL_RESPONSE_1, HOSPITAL_RESPONSE_2]
        mock_activate.return_value = {}

        response = _upload(client, VALID_CSV_TWO_ROWS)

    data = response.get_json()
    assert uuid_pattern.match(data["batch_id"])


def test_hospital_row_numbers_are_1_indexed(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = [HOSPITAL_RESPONSE_1, HOSPITAL_RESPONSE_2]
        mock_activate.return_value = {}

        response = _upload(client, VALID_CSV_TWO_ROWS)

    hospitals = response.get_json()["hospitals"]
    assert hospitals[0]["row"] == 1
    assert hospitals[1]["row"] == 2


def test_successful_hospital_has_no_error_key(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.return_value = HOSPITAL_RESPONSE_1
        mock_activate.return_value = {}

        csv_content = b"name,address\nGeneral Hospital,123 Main St\n"
        response = _upload(client, csv_content)

    hospital = response.get_json()["hospitals"][0]
    assert "error" not in hospital


def test_timeout_error_all_rows_returns_502(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create:
        mock_create.side_effect = req_lib.exceptions.Timeout("Request timed out")

        response = _upload(client, VALID_CSV_TWO_ROWS)

    assert response.status_code == 502
    data = response.get_json()
    assert data["processed_hospitals"] == 0
    assert data["failed_hospitals"] == 2


def test_http_4xx_from_external_api_marks_row_failed(client):
    mock_http_resp = type(
        "R", (), {"status_code": 422, "text": "Unprocessable Entity",
                  "json": lambda self: {"detail": "validation error"}}
    )()
    http_error = req_lib.exceptions.HTTPError(response=mock_http_resp)

    with patch("app.services.hospital_client.create_hospital") as mock_create:
        mock_create.side_effect = http_error

        response = _upload(client, VALID_CSV_TWO_ROWS)

    assert response.status_code == 502
    data = response.get_json()
    assert data["failed_hospitals"] == 2
    for hospital in data["hospitals"]:
        assert hospital["status"] == "failed"
        assert "error" in hospital


def test_activate_not_called_when_any_row_fails(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = [
            HOSPITAL_RESPONSE_1,
            req_lib.exceptions.ConnectionError("fail"),
        ]

        _upload(client, VALID_CSV_TWO_ROWS)

    mock_activate.assert_not_called()


def test_phone_passed_to_external_api_when_provided(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.return_value = HOSPITAL_RESPONSE_1
        mock_activate.return_value = {}

        csv_content = b"name,address,phone\nGeneral Hospital,123 Main St,555-1234\n"
        _upload(client, csv_content)

    _, kwargs = mock_create.call_args
    assert kwargs.get("phone") == "555-1234"


def test_phone_is_none_when_csv_value_is_empty(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.return_value = HOSPITAL_RESPONSE_2
        mock_activate.return_value = {}

        csv_content = b"name,address,phone\nCity Clinic,456 Oak Ave,\n"
        _upload(client, csv_content)

    _, kwargs = mock_create.call_args
    assert kwargs.get("phone") is None


def test_whitespace_in_csv_values_is_trimmed(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.return_value = HOSPITAL_RESPONSE_1
        mock_activate.return_value = {}

        csv_content = b"name,address,phone\n  General Hospital  ,  123 Main St  ,  555-1234  \n"
        _upload(client, csv_content)

    _, kwargs = mock_create.call_args
    assert kwargs["name"] == "General Hospital"
    assert kwargs["address"] == "123 Main St"
    assert kwargs["phone"] == "555-1234"


def test_get_batch_status_field_is_completed(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = [HOSPITAL_RESPONSE_1, HOSPITAL_RESPONSE_2]
        mock_activate.return_value = {}

        post_response = _upload(client, VALID_CSV_TWO_ROWS)

    batch_id = post_response.get_json()["batch_id"]
    get_response = client.get(f"/hospitals/bulk/{batch_id}")
    data = get_response.get_json()
    assert data["status"] == "completed"


def test_get_batch_status_field_is_failed_when_all_rows_fail(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create:
        mock_create.side_effect = req_lib.exceptions.ConnectionError("down")

        post_response = _upload(client, VALID_CSV_TWO_ROWS)

    batch_id = post_response.get_json()["batch_id"]
    get_response = client.get(f"/hospitals/bulk/{batch_id}")
    data = get_response.get_json()
    assert data["status"] == "failed"


def test_get_batch_status_field_is_partial(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create:
        mock_create.side_effect = [
            HOSPITAL_RESPONSE_1,
            req_lib.exceptions.ConnectionError("fail"),
        ]

        post_response = _upload(client, VALID_CSV_TWO_ROWS)

    batch_id = post_response.get_json()["batch_id"]
    get_response = client.get(f"/hospitals/bulk/{batch_id}")
    data = get_response.get_json()
    assert data["status"] == "partial"


def test_get_batch_options_preflight_returns_204(client):
    response = client.options("/hospitals/bulk/some-batch-id")
    assert response.status_code == 204


def test_activate_batch_called_with_same_batch_id(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.return_value = HOSPITAL_RESPONSE_1
        mock_activate.return_value = {}

        csv_content = b"name,address\nGeneral Hospital,123 Main St\n"
        response = _upload(client, csv_content)

    returned_batch_id = response.get_json()["batch_id"]
    activated_batch_id = mock_activate.call_args.args[0]
    assert activated_batch_id == returned_batch_id


def test_processing_time_seconds_is_non_negative(client):
    with patch("app.services.hospital_client.create_hospital") as mock_create, patch(
        "app.services.hospital_client.activate_batch"
    ) as mock_activate:
        mock_create.side_effect = [HOSPITAL_RESPONSE_1, HOSPITAL_RESPONSE_2]
        mock_activate.return_value = {}

        response = _upload(client, VALID_CSV_TWO_ROWS)

    data = response.get_json()
    assert isinstance(data["processing_time_seconds"], (int, float))
    assert data["processing_time_seconds"] >= 0
