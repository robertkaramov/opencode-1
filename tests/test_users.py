"""Account management tests."""

from __future__ import annotations

import pytest
from conftest import login

from app.extensions import db
from app.models import ROLE_ADMIN, ROLE_VIEWER, User
from app.services import users as users_service
from app.services.users import UserValidationError


def user_id(app, username: str) -> int:
    with app.app_context():
        user = users_service.get_user_by_username(username)
        assert user is not None
        return user.id


def create_account(app, username: str, password: str, role: str = ROLE_VIEWER) -> int:
    with app.app_context():
        user = users_service.create_user(username, password, role)
        return user.id


def test_admin_sees_accounts_section(client):
    response = client.get("/users/")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Добавить учётную запись" in body
    assert "admin" in body


def test_admin_creates_account_with_hashed_password(app, client):
    response = client.post(
        "/users/",
        data={
            "username": "operator",
            "password": "secret-pass",
            "password_confirm": "secret-pass",
            "role": "viewer",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    body = response.get_data(as_text=True).lower()
    assert "учётная запись «operator» создана" in body

    with app.app_context():
        user = users_service.get_user_by_username("operator")
        assert user is not None
        assert user.role == ROLE_VIEWER
        assert user.password_hash != "secret-pass"
        assert user.check_password("secret-pass")


def test_duplicate_username_is_rejected(app, client):
    create_account(app, "operator", "secret-pass")

    response = client.post(
        "/users/",
        data={
            "username": "operator",
            "password": "secret-pass",
            "password_confirm": "secret-pass",
            "role": "viewer",
        },
    )

    assert response.status_code == 400
    assert "уже существует" in response.get_data(as_text=True)


def test_invalid_account_input_is_reported(client):
    response = client.post(
        "/users/",
        data={
            "username": "a!",
            "password": "1",
            "password_confirm": "2",
            "role": "unknown",
        },
    )

    assert response.status_code == 400
    body = response.get_data(as_text=True)
    assert "Имя пользователя должно содержать" in body
    assert "Пароли не совпадают" in body
    assert "Выберите корректную роль" in body


def test_anonymous_user_cannot_open_accounts_section(anonymous_client):
    response = anonymous_client.get("/users/")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_viewer_cannot_manage_accounts(app):
    create_account(app, "operator", "secret-pass", ROLE_VIEWER)
    viewer_client = app.test_client()
    assert login(viewer_client, "operator", "secret-pass").status_code == 302

    assert viewer_client.get("/users/").status_code == 403
    assert (
        viewer_client.post(
            "/users/",
            data={
                "username": "other",
                "password": "secret-pass",
                "password_confirm": "secret-pass",
                "role": "viewer",
            },
        ).status_code
        == 403
    )


def test_admin_cannot_delete_own_account(app, client):
    admin_id = user_id(app, "admin")

    response = client.post(f"/users/{admin_id}/delete", follow_redirects=True)

    assert response.status_code == 200
    assert "Нельзя удалить собственную" in response.get_data(as_text=True)
    with app.app_context():
        assert users_service.get_user_by_username("admin") is not None


def test_admin_can_delete_another_account(app, client):
    operator_id = create_account(app, "operator", "secret-pass")

    response = client.post(f"/users/{operator_id}/delete", follow_redirects=True)

    assert response.status_code == 200
    assert "Учётная запись «operator» удалена" in response.get_data(as_text=True)
    with app.app_context():
        assert users_service.get_user_by_username("operator") is None


def test_last_admin_cannot_be_deleted(app):
    with app.app_context():
        admin = users_service.get_user_by_username("admin")
        with pytest.raises(UserValidationError, match="последнего администратора"):
            users_service.delete_user(admin)


def test_admin_can_reset_password(app, client):
    operator_id = create_account(app, "operator", "secret-pass")

    response = client.post(
        f"/users/{operator_id}/password",
        data={"password": "brand-new", "password_confirm": "brand-new"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "Пароль пользователя «operator» обновлён" in response.get_data(as_text=True)

    fresh_client = app.test_client()
    assert login(fresh_client, "operator", "brand-new").status_code == 302


# Case-insensitive usernames (SEC-19) -----------------------------------------


def test_mixed_case_username_duplicate_is_rejected(app, client):
    response = client.post(
        "/users/",
        data={
            "username": "Admin",
            "password": "secret-pass",
            "password_confirm": "secret-pass",
            "role": "viewer",
        },
    )

    assert response.status_code == 400
    assert "уже существует" in response.get_data(as_text=True)
    with app.app_context():
        assert len(users_service.list_users()) == 1


def test_mixed_case_duplicate_is_rejected_in_service(app):
    with app.app_context():
        users_service.create_user("operator", "secret-pass")
        for candidate in ("Operator", "OPERATOR", " admin "):
            with pytest.raises(UserValidationError, match="уже существует"):
                users_service.create_user(candidate, "secret-pass")
        assert len(users_service.list_users()) == 2


def test_lookup_is_case_insensitive(app):
    with app.app_context():
        user = users_service.get_user_by_username("ADMIN")

        assert user is not None
        assert user.username == "admin"
        assert users_service.get_user_by_username("  Admin  ") is user


def test_existing_mixed_case_row_blocks_lower_case_duplicate(app):
    with app.app_context():
        legacy = User(username="Operator", role=ROLE_VIEWER)
        legacy.set_password("secret-pass")
        db.session.add(legacy)
        db.session.commit()

        assert users_service.get_user_by_username("OPERATOR").id == legacy.id
        with pytest.raises(UserValidationError, match="уже существует"):
            users_service.create_user("operator", "other-pass")


def test_login_is_case_insensitive(anonymous_client):
    response = login(anonymous_client, "ADMIN", "admin")

    assert response.status_code == 302
    assert anonymous_client.get("/").status_code == 200


def test_ensure_default_admin_ignores_case_and_keeps_password(app):
    with app.app_context():
        existing = users_service.get_user_by_username("admin")
        existing_id = existing.id

        assert users_service.ensure_default_admin("Admin", "other-password") is None

        user = users_service.get_user_by_username("admin")
        assert user.id == existing_id
        assert len(users_service.list_users()) == 1
        assert user.check_password("admin")
        assert not user.check_password("other-password")


def test_ensure_default_admin_does_not_duplicate_legacy_mixed_case_row(app):
    with app.app_context():
        for user in users_service.list_users():
            db.session.delete(user)
        db.session.commit()
        legacy = User(username="ADMIN", role=ROLE_ADMIN)
        legacy.set_password("original-pass")
        db.session.add(legacy)
        db.session.commit()

        assert users_service.ensure_default_admin("admin", "other-password") is None

        accounts = users_service.list_users()
        assert [account.username for account in accounts] == ["ADMIN"]
        assert accounts[0].check_password("original-pass")

