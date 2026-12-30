"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BACKEND_DIR / ".env")


def _build_mysql_uri() -> str:
    """Build a SQLAlchemy MySQL URI from environment variables."""
    explicit_uri = os.getenv("DATABASE_URL")
    if explicit_uri:
        return explicit_uri

    db_user = os.getenv("DB_USER", "")
    db_password = os.getenv("DB_PASSWORD", "")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "3306")
    db_name = os.getenv("DB_NAME", "smart_complaint_system")

    if db_user:
        encoded_user = quote_plus(db_user)
        encoded_password = quote_plus(db_password)
        return (
            f"mysql+pymysql://{encoded_user}:{encoded_password}"
            f"@{db_host}:{db_port}/{db_name}?charset=utf8mb4"
        )

    # Empty URI forces explicit configuration before database access in prod/dev.
    return f"mysql+pymysql://{db_host}:{db_port}/{db_name}?charset=utf8mb4"


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_cors_origins(value: str | None) -> list[str] | str:
    if not value or value.strip() == "*":
        return "*"
    return [origin.strip() for origin in value.split(",") if origin.strip()]


class BaseConfig:
    """Shared defaults for all environments."""

    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-only-secret-key-change-me")
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "dev-only-jwt-secret-change-me")
    JWT_ACCESS_TOKEN_EXPIRES: timedelta = timedelta(
        hours=int(os.getenv("JWT_EXPIRES_HOURS", "8"))
    )
    JWT_TOKEN_LOCATION: list[str] = ["headers"]
    JWT_HEADER_NAME: str = "Authorization"
    JWT_HEADER_TYPE: str = "Bearer"

    SQLALCHEMY_DATABASE_URI: str = _build_mysql_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_ENGINE_OPTIONS: dict[str, object] = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    UPLOAD_FOLDER: str = os.getenv("UPLOAD_FOLDER", str(BACKEND_DIR / "uploads"))
    MAX_CONTENT_LENGTH: int = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(5 * 1024 * 1024)))
    ALLOWED_IMAGE_EXTENSIONS: frozenset[str] = frozenset({"png", "jpg", "jpeg", "webp"})

    ML_MODELS_DIR: str = os.getenv("ML_MODELS_DIR", str(PROJECT_ROOT / "ml" / "models"))
    AI_CONFIDENCE_THRESHOLD: float = float(os.getenv("AI_CONFIDENCE_THRESHOLD", "0.55"))
    REQUIRE_MODELS_ON_STARTUP: bool = _parse_bool(
        os.getenv("REQUIRE_MODELS_ON_STARTUP"), default=False
    )

    CORS_ORIGINS: list[str] | str = _parse_cors_origins(os.getenv("CORS_ORIGINS", "*"))
    DEFAULT_PAGE_SIZE: int = int(os.getenv("DEFAULT_PAGE_SIZE", "20"))
    MAX_PAGE_SIZE: int = int(os.getenv("MAX_PAGE_SIZE", "100"))

    DEBUG: bool = False
    TESTING: bool = False


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG: bool = _parse_bool(os.getenv("FLASK_DEBUG"), default=False)


class ProductionConfig(BaseConfig):
    """Production configuration requiring explicit secrets and DB credentials."""

    DEBUG: bool = False
    TESTING: bool = False

    @classmethod
    def validate(cls) -> None:
        missing: list[str] = []
        if not os.getenv("SECRET_KEY"):
            missing.append("SECRET_KEY")
        if not os.getenv("JWT_SECRET_KEY"):
            missing.append("JWT_SECRET_KEY")
        if not os.getenv("DATABASE_URL") and not (
            os.getenv("DB_USER") and os.getenv("DB_PASSWORD") and os.getenv("DB_HOST")
        ):
            missing.append("DATABASE_URL (or DB_USER, DB_PASSWORD, DB_HOST)")
        if missing:
            raise ValueError(
                "Missing required production environment variables: " + ", ".join(missing)
            )


class TestingConfig(BaseConfig):
    """Isolated testing configuration that never targets production data."""

    TESTING: bool = True
    DEBUG: bool = False
    SECRET_KEY: str = "test-secret-key-not-for-production"
    JWT_SECRET_KEY: str = "test-jwt-secret-key-not-for-production"
    SQLALCHEMY_ENGINE_OPTIONS: dict[str, object] = {}
    REQUIRE_MODELS_ON_STARTUP: bool = False

    _test_db_uri = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
    _prod_db_uri = os.getenv("DATABASE_URL", "")
    if _prod_db_uri and _test_db_uri == _prod_db_uri:
        raise ValueError("TEST_DATABASE_URL must not match production DATABASE_URL.")
    SQLALCHEMY_DATABASE_URI: str = _test_db_uri


CONFIG_BY_NAME: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config(config_name: str | None = None) -> type[BaseConfig]:
    """Resolve configuration class by explicit name or FLASK_ENV."""
    name = (config_name or os.getenv("FLASK_ENV") or "development").strip().lower()
    if name not in CONFIG_BY_NAME:
        raise ValueError(
            f"Unknown config name '{name}'. Expected one of: {', '.join(sorted(CONFIG_BY_NAME))}."
        )
    return CONFIG_BY_NAME[name]
