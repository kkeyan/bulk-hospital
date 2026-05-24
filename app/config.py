import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    _db_url = os.environ.get("DATABASE_URL", "sqlite:///paribus.db")
    if _db_url.startswith("postgres://"):
        _db_url = _db_url.replace("postgres://", "postgresql://", 1)
    SQLALCHEMY_DATABASE_URI = _db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    HOSPITAL_API_BASE_URL = os.environ.get(
        "HOSPITAL_API_BASE_URL", "https://hospital-directory.onrender.com"
    ).rstrip("/")
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")
    REQUEST_TIMEOUT = int(os.environ.get("REQUEST_TIMEOUT", "30"))
    MAX_RETRY_ATTEMPTS = max(1, int(os.environ.get("MAX_RETRY_ATTEMPTS", "3")))
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


config_map = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
