import os
from typing import Optional

from flask import Flask
from flask_cors import CORS

from app.config import config_map
from app.extensions import db


def create_app(config_name: Optional[str] = None) -> Flask:
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    app = Flask(__name__)
    cfg = config_map.get(config_name, config_map["development"])
    app.config.from_object(cfg)
    if not app.config.get("SECRET_KEY"):
        app.logger.warning("No SECRET_KEY set in environment variables")

    db.init_app(app)

    origins = app.config.get("CORS_ORIGINS", "*")
    if isinstance(origins, str) and origins != "*":
        origins = [o.strip() for o in origins.split(",")]

    CORS(
        app,
        origins=origins,
        methods=["GET", "POST", "OPTIONS", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
    )

    from app.routes import health_bp, hospitals_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(hospitals_bp)

    with app.app_context():
        from app.models import batch as _models  # noqa: F401

        db.create_all()

    return app
