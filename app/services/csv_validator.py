import csv
import io
from typing import Any, Dict, List, Optional, Tuple

MAX_HOSPITALS = 20
REQUIRED_HEADERS = {"name", "address"}


def validate_csv(
    file_storage,
) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str], Optional[int]]:
    if file_storage is None:
        return None, "No file provided", 400

    filename = file_storage.filename or ""
    if not filename.lower().endswith(".csv"):
        return None, "File must have a .csv extension", 400

    try:
        content = file_storage.read().decode("utf-8-sig")
        file_storage.seek(0)
    except Exception:
        return None, "Could not read file contents", 400

    reader = csv.DictReader(io.StringIO(content))

    if not reader.fieldnames:
        return None, "CSV file is empty or has no headers", 400

    headers = {h.strip().lower() for h in reader.fieldnames}
    missing = REQUIRED_HEADERS - headers
    if missing:
        return None, f"Missing required headers: {', '.join(sorted(missing))}", 400

    rows = []
    errors = []
    for i, row in enumerate(reader, start=1):
        normalized = {
            k.strip().lower(): (v.strip() if v else "")
            for k, v in row.items()
            if k
        }
        name = normalized.get("name", "")
        address = normalized.get("address", "")
        phone = normalized.get("phone", "") or None

        if not name:
            errors.append(f"Row {i}: name is required")
        if not address:
            errors.append(f"Row {i}: address is required")

        if not errors:
            rows.append({"name": name, "address": address, "phone": phone})

    if errors:
        return None, "; ".join(errors), 400

    if not rows:
        return None, "CSV file contains no data rows", 400

    if len(rows) > MAX_HOSPITALS:
        return (
            None,
            f"CSV exceeds maximum of {MAX_HOSPITALS} hospitals (found {len(rows)})",
            413,
        )

    return rows, None, None
