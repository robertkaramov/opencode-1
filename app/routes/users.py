"""Account management routes (administrators only)."""

from __future__ import annotations

from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.models import ROLE_LABELS, ROLES
from app.services import users as users_service
from app.services.users import UserValidationError

users_blueprint = Blueprint("users", __name__, url_prefix="/users")


def admin_required(view):
    """Require an authenticated administrator for the wrapped view."""

    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


@users_blueprint.get("/")
@admin_required
def index():
    return _render_index()


@users_blueprint.post("/")
@admin_required
def create():
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    confirmation = request.form.get("password_confirm", "")
    role = request.form.get("role", ROLES[-1])

    try:
        users_service.create_user(username, password, role, confirmation)
    except UserValidationError as error:
        return _render_index(
            errors=error.messages,
            form={"username": username, "role": role},
            status=400,
        )

    flash(
        f"Учётная запись «{users_service.normalize_username(username)}» создана.", "ok"
    )
    return redirect(url_for("users.index"))


def _render_index(errors=None, form=None, status: int = 200):
    html = render_template(
        "users/index.html",
        users=users_service.list_users(),
        roles=ROLES,
        role_labels=ROLE_LABELS,
        min_password_length=users_service.MIN_PASSWORD_LENGTH,
        errors=errors,
        form=form or {"username": "", "role": ROLES[-1]},
    )
    return html, status


@users_blueprint.post("/<int:user_id>/password")
@admin_required
def reset_password(user_id: int):
    user = users_service.get_user(user_id)
    if user is None:
        abort(404)

    password = request.form.get("password", "")
    confirmation = request.form.get("password_confirm", "")
    try:
        users_service.change_password(user, password, confirmation)
    except UserValidationError as error:
        for message in error.messages:
            flash(message, "error")
        return redirect(url_for("users.index"))

    flash(f"Пароль пользователя «{user.username}» обновлён.", "ok")
    return redirect(url_for("users.index"))


@users_blueprint.post("/<int:user_id>/delete")
@admin_required
def delete(user_id: int):
    user = users_service.get_user(user_id)
    if user is None:
        abort(404)

    try:
        users_service.delete_user(user, actor=current_user)
    except UserValidationError as error:
        for message in error.messages:
            flash(message, "error")
        return redirect(url_for("users.index"))

    flash(f"Учётная запись «{user.username}» удалена.", "ok")
    return redirect(url_for("users.index"))
