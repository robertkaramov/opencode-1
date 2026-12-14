"""Application factory."""

from __future__ import annotations

import logging
import os
from typing import Optional

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from app.extensions import db, login_manager
from app.routes.api import api_blueprint
from app.routes.auth import auth_blueprint
from app.routes.dashboard import dashboard_blueprint
from app.routes.users import users_blueprint
from app.security import init_security, validate_csrf_token
from app.services import users as users_service
from app.services.metrics import MetricsService
from app.services.system.base import SystemCollector
from app.services.system.factory import create_collector
from config import get_config


def create_app(
    config_name: Optional[str] = None,
    collector: Optional[SystemCollector] = None,
) -> Flask:
    """Build the Flask application.

    ``collector`` is injectable so tests (or future platform plugins) can supply
    their own :class:`SystemCollector` implementation.
    """
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    _configure_logging(app)
    _init_database(app)
    _init_metrics(app, collector)

    init_security(app)
    login_manager.init_app(app)

    app.register_blueprint(auth_blueprint)
    app.register_blueprint(dashboard_blueprint)
    app.register_blueprint(users_blueprint)
    app.register_blueprint(api_blueprint)

    @app.before_request
    def protect_forms_from_csrf():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            validate_csrf_token()

    @app.before_request
    def ensure_metrics_sampler():
        app.extensions["metrics_service"].ensure_started()

    _register_error_handlers(app)

    app.logger.info(
        "System monitor initialized for platform %s (refresh %.1fs)",
        app.extensions["metrics_service"].platform_name,
        app.config["METRICS_REFRESH_SECONDS"],
    )
    return app


def _configure_logging(app: Flask) -> None:
    level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    app.logger.setLevel(level)


def _init_database(app: Flask) -> None:
    instance_dir = app.instance_path
    os.makedirs(instance_dir, exist_ok=True)

    db.init_app(app)
    with app.app_context():
        db.create_all()
        seeded = users_service.ensure_default_admin(
            app.config["DEFAULT_ADMIN_USERNAME"],
            app.config["DEFAULT_ADMIN_PASSWORD"],
        )
        if seeded is not None:
            app.logger.warning(
                "Created administrator %r with the configured password. "
                "Change it before exposing the app publicly.",
                seeded.username,
            )


def _init_metrics(app: Flask, collector: Optional[SystemCollector]) -> None:
    metrics_service = MetricsService(
        collector=collector or create_collector(),
        refresh_seconds=app.config["METRICS_REFRESH_SECONDS"],
        top_process_limit=app.config["TOP_PROCESS_LIMIT"],
        sampler_enabled=app.config["METRICS_SAMPLER_ENABLED"],
    )
    app.extensions["metrics_service"] = metrics_service


def _register_error_handlers(app: Flask) -> None:
    def render_http_error(error: HTTPException):
        if request.path.startswith("/api/"):
            return (
                jsonify({"error": error.name, "message": error.description}),
                error.code,
            )
        return (
            render_template(
                "error.html",
                code=error.code,
                name=error.name,
                message=error.description,
            ),
            error.code,
        )

    for status in (400, 403, 404):
        app.register_error_handler(status, render_http_error)
