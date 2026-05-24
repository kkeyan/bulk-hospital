import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Tuple

import requests
from flask import current_app

from app.extensions import db
from app.models.batch import Batch, HospitalResult
from app.services import hospital_client

MAX_WORKERS = 5


def _create_hospital_in_context(
    app: Any, name: str, address: str, phone: Optional[str], batch_id: str
) -> Dict[str, Any]:
    with app.app_context():
        return hospital_client.create_hospital(
            name=name, address=address, phone=phone, batch_id=batch_id
        )


def process_bulk_upload(
    rows: List[Dict[str, Any]]
) -> Tuple[Dict[str, Any], int]:
    app = current_app._get_current_object()
    batch_id = str(uuid.uuid4())
    start_time = time.time()

    hospital_results: List[Optional[Dict[str, Any]]] = [None] * len(rows)
    processed = 0
    failed = 0

    with ThreadPoolExecutor(max_workers=min(len(rows), MAX_WORKERS)) as executor:
        future_to_row = {
            executor.submit(
                _create_hospital_in_context,
                app,
                row["name"],
                row["address"],
                row.get("phone"),
                batch_id,
            ): (i, row)
            for i, row in enumerate(rows, start=1)
        }

        for future in as_completed(future_to_row):
            i, row = future_to_row[future]
            try:
                hospital = future.result()
                hospital_id = hospital.get("id") if isinstance(hospital, dict) else None
                hospital_results[i - 1] = {
                    "row": i,
                    "hospital_id": hospital_id,
                    "name": row["name"],
                    "status": "created",
                    "error": None,
                }
                processed += 1
            except requests.exceptions.RequestException as exc:
                failed += 1
                hospital_results[i - 1] = {
                    "row": i,
                    "hospital_id": None,
                    "name": row["name"],
                    "status": "failed",
                    "error": _extract_error(exc),
                }

    batch_activated = False

    if failed == 0 and processed > 0:
        try:
            hospital_client.activate_batch(batch_id)
            batch_activated = True
            for r in hospital_results:
                r["status"] = "created_and_activated"
        except requests.exceptions.RequestException as exc:
            activation_error = _extract_error(exc)
            for r in hospital_results:
                r["status"] = "activation_failed"
                r["error"] = activation_error

    processing_time = round(time.time() - start_time, 3)

    if processed == 0 and failed > 0:
        status = "failed"
    elif failed > 0:
        status = "partial"
    elif batch_activated:
        status = "completed"
    else:
        status = "created"

    _persist_batch(
        batch_id=batch_id,
        total=len(rows),
        processed=processed,
        failed=failed,
        processing_time=processing_time,
        activated=batch_activated,
        status=status,
        results=hospital_results,
    )

    response_data = {
        "batch_id": batch_id,
        "total_hospitals": len(rows),
        "processed_hospitals": processed,
        "failed_hospitals": failed,
        "processing_time_seconds": processing_time,
        "batch_activated": batch_activated,
        "hospitals": [_format_result(r) for r in hospital_results],
    }

    http_status = 502 if (processed == 0 and failed > 0) else 200
    return response_data, http_status


def get_batch(batch_id: str) -> Optional[Batch]:
    return Batch.query.filter_by(batch_id=batch_id).first()


def _format_result(r: Dict[str, Any]) -> Dict[str, Any]:
    result = {
        "row": r["row"],
        "hospital_id": r["hospital_id"],
        "name": r["name"],
        "status": r["status"],
    }
    if r.get("error"):
        result["error"] = r["error"]
    return result


def _extract_error(exc: requests.exceptions.RequestException) -> str:
    if hasattr(exc, "response") and exc.response is not None:
        try:
            body = exc.response.json()
            if isinstance(body, dict):
                detail = body.get("detail") or body.get("message") or body.get("error")
                if detail:
                    return str(detail)
            return str(body)
        except Exception:
            return exc.response.text or str(exc)
    return str(exc)


def _persist_batch(
    batch_id: str,
    total: int,
    processed: int,
    failed: int,
    processing_time: float,
    activated: bool,
    status: str,
    results: List[Optional[Dict[str, Any]]],
) -> None:
    try:
        batch = Batch(
            batch_id=batch_id,
            total_hospitals=total,
            processed_hospitals=processed,
            failed_hospitals=failed,
            processing_time_seconds=processing_time,
            batch_activated=activated,
            status=status,
        )
        db.session.add(batch)
        db.session.flush()

        for r in results:
            db.session.add(
                HospitalResult(
                    batch_id=batch_id,
                    row_number=r["row"],
                    hospital_id=r.get("hospital_id"),
                    name=r["name"],
                    status=r["status"],
                    error=r.get("error"),
                )
            )

        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
