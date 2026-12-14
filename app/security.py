"""Lightweight CSRF protection shared by HTML forms.

The app does not use Flask-WTF, so tokens are generated per session and stored
with ``itsdangerous``-free simplicity: a random value in the signed Flask
session cookie is compared against a hidden form field.
"""

from __future__ import annotations

import hmac
import secrets

from flask import abort, current_app, request, session

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FIELD_NAME = "csrf_token"


def get_csrf_token() -> str:
    """Return the session CSRF token, creating one on first use."""
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def validate_csrf_token() -> None:
    """Abort the request when the submitted token does not match the session."""
    if not current_app.config.get("CSRF_ENABLED", True):
        return

    submitted = request.form.get(CSRF_FIELD_NAME, "")
    expected = session.get(CSRF_SESSION_KEY, "")
    if not expected or not submitted or not hmac.compare_digest(submitted, expected):
        abort(400, description="CSRF-токен отсутствует или недействителен.")


def init_security(app) -> None:
    """Expose ``csrf_token()`` to every Jinja2 template."""

    @app.context_processor
    def inject_csrf_token():
        return {"csrf_token": get_csrf_token, "csrf_field_name": CSRF_FIELD_NAME}
