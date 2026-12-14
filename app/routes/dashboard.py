"""Web dashboard blueprint."""

from __future__ import annotations

from flask import Blueprint, current_app, render_template
from flask_login import login_required

dashboard_blueprint = Blueprint("dashboard", __name__)


@dashboard_blueprint.get("/")
@login_required
def index():
    return render_template(
        "dashboard.html",
        refresh_seconds=current_app.config["METRICS_REFRESH_SECONDS"],
        top_process_limit=current_app.config["TOP_PROCESS_LIMIT"],
    )
