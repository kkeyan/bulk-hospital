from flask import Blueprint, Response, current_app, request

from app.extensions import db
from app.responses import error, success
from app.services import bulk_service
from app.services.csv_validator import validate_csv

hospitals_bp = Blueprint("hospitals", __name__)
health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health():
    db_status = "healthy"
    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        db_status = "unhealthy"

    status = "healthy" if db_status == "healthy" else "degraded"
    http_code = 200 if status == "healthy" else 503
    return success(
        {
            "status": status,
            "service": "hospital-bulk-processing-api",
            "database": db_status,
        },
        http_code,
    )


@hospitals_bp.route("/hospitals/bulk", methods=["POST", "OPTIONS"])
def bulk_upload():
    if request.method == "OPTIONS":
        return _cors_preflight_response()

    file = request.files.get("file")
    rows, err, status_code = validate_csv(file)

    if err:
        return error(err, status_code)

    try:
        result, http_status = bulk_service.process_bulk_upload(rows)
        return success(result, http_status)
    except Exception as exc:
        current_app.logger.error("Unexpected error during bulk upload: %s", exc)
        return error("An unexpected error occurred", 500)


@hospitals_bp.route("/hospitals/bulk/<batch_id>", methods=["GET", "OPTIONS"])
def get_batch(batch_id):
    if request.method == "OPTIONS":
        return _cors_preflight_response()

    batch = bulk_service.get_batch(batch_id)
    if not batch:
        return error("Batch not found", 404)

    return success(batch.to_dict())


@hospitals_bp.route("/hospitals/validate-csv", methods=["POST", "OPTIONS"])
def validate_csv_endpoint():
    if request.method == "OPTIONS":
        return _cors_preflight_response()

    file = request.files.get("file")
    rows, err, status_code = validate_csv(file)

    if err:
        return success({"valid": False, "error": err}, status_code)

    return success({"valid": True, "total_rows": len(rows), "hospitals": rows})


def _cors_preflight_response() -> Response:
    return Response(status=204)
