import time
from typing import Any, Dict, Optional, Union

import requests
from flask import current_app

RETRY_BACKOFF = 0.5


def _make_request(method: str, url: str, **kwargs) -> requests.Response:
    max_attempts = max(1, current_app.config.get("MAX_RETRY_ATTEMPTS", 3))
    last_exc: Optional[
        Union[requests.exceptions.ConnectionError, requests.exceptions.Timeout]
    ] = None

    for attempt in range(max_attempts):
        try:
            response = requests.request(method, url, **kwargs)
            return response
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
            last_exc = exc
            if attempt < max_attempts - 1:
                time.sleep(RETRY_BACKOFF * (attempt + 1))

    raise last_exc  # type: ignore[misc]  # always set: loop runs at least once


def create_hospital(
    name: str, address: str, phone: Optional[str], batch_id: str
) -> Dict[str, Any]:
    base_url = current_app.config["HOSPITAL_API_BASE_URL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]

    payload: Dict[str, Any] = {
        "name": name,
        "address": address,
        "creation_batch_id": batch_id,
    }
    if phone:
        payload["phone"] = phone

    response = _make_request(
        "POST",
        f"{base_url}/hospitals/",
        json=payload,
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def activate_batch(batch_id: str) -> Any:
    base_url = current_app.config["HOSPITAL_API_BASE_URL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]

    response = _make_request(
        "PATCH",
        f"{base_url}/hospitals/batch/{batch_id}/activate",
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()
