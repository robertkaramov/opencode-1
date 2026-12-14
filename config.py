from __future__ import annotations

import os
import secrets
from typing import Dict, Optional, Type

from dotenv import load_dotenv
from sqlalchemy.pool import StaticPool

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
DEFAULT_DATABASE_URI = f"sqlite:///{os.path.join(INSTANCE_DIR, 'monitor.db')}"

load_dotenv(os.path.join(BASE_DIR, ".env"))


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)

    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "5000"))
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    METRICS_REFRESH_SECONDS = float(os.getenv("METRICS_REFRESH_SECONDS", "2"))
    TOP_PROCESS_LIMIT = int(os.getenv("TOP_PROCESS_LIMIT", "10"))
    METRICS_SAMPLER_ENABLED = True

    # Accounts -------------------------------------------------------------
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or DEFAULT_DATABASE_URI
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    DEFAULT_ADMIN_USERNAME = os.getenv("DEFAULT_ADMIN_USERNAME", "admin")
    DEFAULT_ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin")
    PASSWORD_HASH_METHOD = os.getenv("PASSWORD_HASH_METHOD", "pbkdf2:sha256:600000")

    # Session / form protection -------------------------------------------
    CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    METRICS_SAMPLER_ENABLED = False
    SECRET_KEY = "testing-secret-key"

    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "poolclass": StaticPool,
        "connect_args": {"check_same_thread": False},
    }
    CSRF_ENABLED = False
    DEFAULT_ADMIN_USERNAME = "admin"
    DEFAULT_ADMIN_PASSWORD = "admin"
    PASSWORD_HASH_METHOD = "pbkdf2:sha256:1000"


CONFIGS: Dict[str, Type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config(name: Optional[str] = None) -> Type[BaseConfig]:
    resolved = (name or os.getenv("APP_ENV") or "development").lower()
    config_class = CONFIGS.get(resolved)
    if config_class is None:
        raise ValueError(
            f"Unknown configuration '{resolved}'. Available: {', '.join(sorted(CONFIGS))}."
        )
    return config_class
