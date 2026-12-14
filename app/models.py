"""Database models for user accounts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from flask import current_app, has_app_context
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager

ROLE_ADMIN = "admin"
ROLE_VIEWER = "viewer"
ROLES = (ROLE_ADMIN, ROLE_VIEWER)
ROLE_LABELS = {ROLE_ADMIN: "Администратор", ROLE_VIEWER: "Наблюдатель"}

# Werkzeug defaults to scrypt, which is unavailable in some Python builds
# (e.g. the system Python on macOS uses LibreSSL). PBKDF2-SHA256 is portable and
# is an OWASP-recommended password hashing algorithm.
PASSWORD_HASH_METHOD = "pbkdf2:sha256:600000"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Account that can sign in to the dashboard."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(16), nullable=False, default=ROLE_VIEWER)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        # Usernames are stored lower-cased; this keeps concurrent inserts of
        # case variants from creating two accounts for the same name.
        db.Index(
            "uq_users_username_lower",
            db.func.lower(username),
            unique=True,
        ),
    )

    def set_password(self, password: str) -> None:
        """Store a salted password hash, never the plaintext value."""
        method = PASSWORD_HASH_METHOD
        if has_app_context():
            method = current_app.config.get("PASSWORD_HASH_METHOD", method)
        self.password_hash = generate_password_hash(password, method=method)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.role, self.role)

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"<User {self.username!r} role={self.role!r}>"


@login_manager.user_loader
def load_user(user_id: str) -> Optional[User]:
    """Restore the logged-in user from the session on each request."""
    try:
        identifier = int(user_id)
    except (TypeError, ValueError):
        return None
    return db.session.get(User, identifier)
