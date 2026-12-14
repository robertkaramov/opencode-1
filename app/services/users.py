"""User account business logic.

Routes stay thin: they parse the request, delegate to these functions and map
:class:`UserValidationError` to flash messages.
"""

from __future__ import annotations

import re
from typing import List, Optional

from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ROLE_ADMIN, ROLE_VIEWER, ROLES, User

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]{3,32}$")
MIN_PASSWORD_LENGTH = 4
MAX_PASSWORD_LENGTH = 128


class UserValidationError(Exception):
    """Raised when account input fails validation."""

    def __init__(self, messages: List[str]) -> None:
        self.messages = messages
        super().__init__("; ".join(messages))


def normalize_username(username: str) -> str:
    """Return the canonical username: trimmed and lower-cased.

    Usernames are case-insensitive, so ``Admin`` and ``admin`` can never become
    two distinct accounts that are easy to confuse in support and audit logs.
    """
    return (username or "").strip().lower()


def validate_username(username: str) -> List[str]:
    if not username:
        return ["Укажите имя пользователя."]
    if not USERNAME_PATTERN.match(username):
        return [
            "Имя пользователя должно содержать 3–32 символа: "
            "латинские буквы, цифры, точку, дефис или подчёркивание. "
            "Имя сохраняется в нижнем регистре."
        ]
    return []


def validate_password(password: str, confirmation: Optional[str] = None) -> List[str]:
    errors: List[str] = []
    if not password:
        errors.append("Укажите пароль.")
    elif len(password) < MIN_PASSWORD_LENGTH:
        errors.append(f"Пароль должен содержать минимум {MIN_PASSWORD_LENGTH} символа.")
    elif len(password) > MAX_PASSWORD_LENGTH:
        errors.append(f"Пароль должен быть короче {MAX_PASSWORD_LENGTH} символов.")

    if confirmation is not None and password != confirmation:
        errors.append("Пароли не совпадают.")
    return errors


def validate_role(role: str) -> List[str]:
    if role not in ROLES:
        return ["Выберите корректную роль."]
    return []


def get_user(user_id: int) -> Optional[User]:
    return db.session.get(User, user_id)


def get_user_by_username(username: str) -> Optional[User]:
    normalized = normalize_username(username)
    if not normalized:
        return None
    # Compare case-insensitively so rows stored before lower-casing became the
    # canonical form (e.g. "Admin") are still found. Rows are parameterised, no
    # string interpolation. If legacy duplicates exist, the oldest row wins.
    statement = (
        db.select(User)
        .where(db.func.lower(User.username) == normalized)
        .order_by(User.id.asc())
        .limit(1)
    )
    return db.session.execute(statement).scalars().first()


def list_users() -> List[User]:
    statement = db.select(User).order_by(User.username.asc())
    return list(db.session.execute(statement).scalars().all())


def create_user(
    username: str,
    password: str,
    role: str = ROLE_VIEWER,
    password_confirmation: Optional[str] = None,
) -> User:
    normalized = normalize_username(username)
    errors = (
        validate_username(normalized)
        + validate_password(password, password_confirmation)
        + validate_role(role)
    )
    if not errors and get_user_by_username(normalized) is not None:
        errors = [f"Пользователь «{normalized}» уже существует."]
    if errors:
        raise UserValidationError(errors)

    user = User(username=normalized, role=role)
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError as error:  # concurrent insert of the same username
        db.session.rollback()
        raise UserValidationError(
            [f"Пользователь «{normalized}» уже существует."]
        ) from error
    return user


def change_password(
    user: User, password: str, confirmation: Optional[str] = None
) -> None:
    errors = validate_password(password, confirmation)
    if errors:
        raise UserValidationError(errors)

    user.set_password(password)
    db.session.commit()


def delete_user(user: User, actor: Optional[User] = None) -> None:
    if actor is not None and user.id == actor.id:
        raise UserValidationError(["Нельзя удалить собственную учётную запись."])
    if user.is_admin and _count_admins() <= 1:
        raise UserValidationError(["Нельзя удалить последнего администратора."])

    db.session.delete(user)
    db.session.commit()


def authenticate(username: str, password: str) -> Optional[User]:
    user = get_user_by_username(username)
    if user is None or not user.check_password(password):
        return None
    return user


def ensure_default_admin(username: str, password: str) -> Optional[User]:
    """Create the bootstrap administrator once; never overwrite an existing one."""
    if get_user_by_username(username) is not None:
        return None

    user = User(username=normalize_username(username), role=ROLE_ADMIN)
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:  # another worker created it first
        db.session.rollback()
        return None
    return user


def _count_admins() -> int:
    statement = (
        db.select(db.func.count()).select_from(User).where(User.role == ROLE_ADMIN)
    )
    return int(db.session.execute(statement).scalar_one())
