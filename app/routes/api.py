"""JSON API blueprint."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, jsonify
from flask_login import current_user
from werkzeug.exceptions import HTTPException

from app.services.metrics import MetricsService
from app.services.serialization import to_jsonable

api_blueprint = Blueprint("api", __name__, url_prefix="/api/v1")


@api_blueprint.before_request
def require_authentication():
    """The API exposes host details, so it follows the same auth as the UI."""
    if not current_user.is_authenticated:
        return (
            jsonify(
                {
                    "error": "Unauthorized",
                    "message": "Требуется авторизация. Войдите через /login.",
                }
            ),
            401,
        )
    return None


def _metrics_service() -> MetricsService:
    return current_app.extensions["metrics_service"]


@api_blueprint.get("/system")
def get_system_snapshot():
    snapshot = _metrics_service().get_snapshot()
    if snapshot is None:
        abort(503, description=_metrics_service().last_error or "System metrics are not available yet.")
    return jsonify(to_jsonable(snapshot))


@api_blueprint.get("/health")
def get_health():
    service = _metrics_service()
    snapshot = service.peek()
    if snapshot is None:
        abort(503, description=service.last_error or "System metrics are not available yet.")

    age_seconds = (datetime.now(timezone.utc) - snapshot.collected_at).total_seconds()
    return jsonify(
        {
            "status": "ok",
            "platform": snapshot.platform,
            "sampled_at": snapshot.collected_at.isoformat(),
            "snapshot_age_seconds": round(age_seconds, 1),
            "last_error": service.last_error,
        }
    )


@api_blueprint.errorhandler(HTTPException)
def handle_http_error(error: HTTPException):
    return jsonify({"error": error.name, "message": error.description}), error.code
