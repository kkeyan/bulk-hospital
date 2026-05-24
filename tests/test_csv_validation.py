import io


def _validate(client, content, filename="hospitals.csv"):
    data = {"file": (io.BytesIO(content), filename)}
    return client.post(
        "/hospitals/validate-csv",
        content_type="multipart/form-data",
        data=data,
    )


def test_validate_valid_csv(client):
    csv_content = b"name,address,phone\nGeneral Hospital,123 Main St,555-1234\n"
    response = _validate(client, csv_content)
    assert response.status_code == 200
    data = response.get_json()
    assert data["valid"] is True
    assert data["total_rows"] == 1
    assert len(data["hospitals"]) == 1
    assert data["hospitals"][0]["name"] == "General Hospital"
    assert data["hospitals"][0]["address"] == "123 Main St"
    assert data["hospitals"][0]["phone"] == "555-1234"


def test_validate_csv_optional_phone(client):
    csv_content = b"name,address\nGeneral Hospital,123 Main St\n"
    response = _validate(client, csv_content)
    assert response.status_code == 200
    data = response.get_json()
    assert data["valid"] is True
    assert data["hospitals"][0]["phone"] is None


def test_validate_missing_file_returns_400(client):
    response = client.post(
        "/hospitals/validate-csv",
        content_type="multipart/form-data",
        data={},
    )
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False
    assert "error" in data


def test_validate_invalid_extension_returns_400(client):
    response = _validate(client, b"name,address\nHosp,Addr", filename="data.txt")
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False


def test_validate_missing_name_header(client):
    csv_content = b"address,phone\n123 Main St,555-1234\n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False
    assert "name" in data["error"]


def test_validate_missing_address_header(client):
    csv_content = b"name,phone\nGeneral Hospital,555-1234\n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False
    assert "address" in data["error"]


def test_validate_too_many_rows_returns_413(client):
    rows = "\n".join(f"Hospital {i},Address {i}" for i in range(1, 22))
    csv_content = f"name,address\n{rows}\n".encode()
    response = _validate(client, csv_content)
    assert response.status_code == 413
    data = response.get_json()
    assert data["valid"] is False


def test_validate_empty_name_returns_400(client):
    csv_content = b"name,address\n,123 Main St\n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False


def test_validate_empty_address_returns_400(client):
    csv_content = b"name,address\nGeneral Hospital,\n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False


def test_validate_multiple_rows(client):
    csv_content = (
        b"name,address,phone\n"
        b"Hospital A,Addr A,111-1111\n"
        b"Hospital B,Addr B,\n"
        b"Hospital C,Addr C,333-3333\n"
    )
    response = _validate(client, csv_content)
    assert response.status_code == 200
    data = response.get_json()
    assert data["total_rows"] == 3
    assert data["hospitals"][1]["phone"] is None


def test_validate_options_preflight_returns_204(client):
    response = client.options("/hospitals/validate-csv")
    assert response.status_code == 204


def test_validate_exactly_20_rows_is_valid(client):
    rows = "\n".join(f"Hospital {i},Address {i}" for i in range(1, 21))
    csv_content = f"name,address\n{rows}\n".encode()
    response = _validate(client, csv_content)
    assert response.status_code == 200
    data = response.get_json()
    assert data["valid"] is True
    assert data["total_rows"] == 20


def test_validate_headers_only_returns_400(client):
    csv_content = b"name,address,phone\n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False


def test_validate_empty_file_returns_400(client):
    response = _validate(client, b"")
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False


def test_validate_case_insensitive_headers(client):
    csv_content = b"NAME,ADDRESS,PHONE\nGeneral Hospital,123 Main St,555-1234\n"
    response = _validate(client, csv_content)
    assert response.status_code == 200
    data = response.get_json()
    assert data["valid"] is True
    assert data["hospitals"][0]["name"] == "General Hospital"


def test_validate_extra_columns_are_ignored(client):
    csv_content = (
        b"name,address,phone,notes,rating\n"
        b"General Hospital,123 Main St,555-1234,Flagship,5\n"
    )
    response = _validate(client, csv_content)
    assert response.status_code == 200
    data = response.get_json()
    assert data["valid"] is True
    assert data["hospitals"][0]["name"] == "General Hospital"


def test_validate_whitespace_in_values_is_trimmed(client):
    csv_content = b"name,address,phone\n  General Hospital  ,  123 Main St  ,  555-1234  \n"
    response = _validate(client, csv_content)
    assert response.status_code == 200
    data = response.get_json()
    hospital = data["hospitals"][0]
    assert hospital["name"] == "General Hospital"
    assert hospital["address"] == "123 Main St"
    assert hospital["phone"] == "555-1234"


def test_validate_whitespace_only_name_is_rejected(client):
    csv_content = b"name,address\n   ,123 Main St\n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False
    assert "name" in data["error"].lower()


def test_validate_whitespace_only_address_is_rejected(client):
    csv_content = b"name,address\nGeneral Hospital,   \n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False
    assert "address" in data["error"].lower()


def test_validate_multiple_rows_all_errors_returned(client):
    csv_content = b"name,address\n,123 Main St\nGeneral Hospital,\n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False
    assert "Row 1" in data["error"]
    assert "Row 2" in data["error"]


def test_validate_bom_prefixed_csv(client):
    csv_content = b"\xef\xbb\xbfname,address,phone\nGeneral Hospital,123 Main St,555-1234\n"
    response = _validate(client, csv_content)
    assert response.status_code == 200
    data = response.get_json()
    assert data["valid"] is True
    assert data["hospitals"][0]["name"] == "General Hospital"


def test_validate_missing_both_required_headers(client):
    csv_content = b"phone,notes\n555-1234,some note\n"
    response = _validate(client, csv_content)
    assert response.status_code == 400
    data = response.get_json()
    assert data["valid"] is False
    assert "name" in data["error"] or "address" in data["error"]


def test_validate_response_content_type_is_json(client):
    csv_content = b"name,address\nGeneral Hospital,123 Main St\n"
    response = _validate(client, csv_content)
    assert response.content_type == "application/json"
