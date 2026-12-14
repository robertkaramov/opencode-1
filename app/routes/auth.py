"""Sign-in and sign-out routes."""

from __future__ import annotations

from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.models import utc_now
from app.services import users as users_service

auth_blueprint = Blueprint("auth", __name__)


@auth_blueprint.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    return render_template("auth/login.html", next_url=_next_url())


@auth_blueprint.post("/login")
def login_submit():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    username = request.form.get("username", "")
    password = request.form.get("password", "")

    user = users_service.authenticate(username, password)
    if user is None:
        flash("Неверное имя пользователя или пароль.", "error")
        return (
            render_template(
                "auth/login.html",
                username=users_service.normalize_username(username),
                next_url=_next_url(),
            ),
            401,
        )

    login_user(user, remember=bool(request.form.get("remember")))
    user.last_login_at = utc_now()
    db.session.commit()

    return redirect(_next_url() or url_for("dashboard.index"))


@auth_blueprint.post("/logout")
@login_required
def logout():
    logout_user()
    flash("Вы вышли из системы.", "ok")
    return redirect(url_for("auth.login"))


def _next_url() -> str:
    """Return a safe local redirect target, ignoring external URLs."""
    candidate = request.values.get("next", "")
    if not candidate:
        return ""
    parts = urlsplit(candidate)
    is_local = candidate.startswith("/") and not candidate.startswith("//")
    if parts.scheme or parts.netloc or not is_local:
        return ""
    return candidate
