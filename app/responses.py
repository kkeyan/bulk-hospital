from typing import Any, Tuple

from flask import jsonify


def success(data: Any, status: int = 200) -> Tuple:
    return jsonify(data), status


def error(message: str, status: int = 400) -> Tuple:
    return jsonify({"error": message}), status
