"""Authentication flow tests."""

from __future__ import annotations

import re

from conftest import login

from app.services import users as users_service


def test_login_page_renders_form(anonymous_client):
    response = anonymous_client.get("/login")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Вход в систему" in body
    assert 'name="username"' in body
    assert 'name="password"' in body


def test_seeded_admin_can_sign_in(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "System Monitor" in response.get_data(as_text=True)


def test_wrong_password_is_rejected(anonymous_client):
    response = login(anonymous_client, password="wrong-password")

    assert response.status_code == 401
    assert "Неверное имя пользователя или пароль" in response.get_data(as_text=True)


def test_default_admin_password_is_stored_as_hash(app):
    with app.app_context():
        admin = users_service.get_user_by_username("admin")

        assert admin is not None
        assert admin.is_admin
        assert admin.password_hash != "admin"
        assert admin.check_password("admin")


def test_logout_ends_session(client):
    response = client.post("/logout")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")

    follow_up = client.get("/")
    assert follow_up.status_code == 302


def test_login_redirects_to_safe_next_path(app):
    test_client = app.test_client()
    response = test_client.post(
        "/login?next=/users/",
        data={"username": "admin", "password": "admin"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/users/")


def test_login_ignores_external_next_path(app):
    test_client = app.test_client()
    response = test_client.post(
        "/login?next=https://evil.example/phish",
        data={"username": "admin", "password": "admin"},
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/"


def test_csrf_token_is_required_for_form_posts(app):
    app.config["CSRF_ENABLED"] = True
    test_client = app.test_client()

    response = test_client.post(
        "/login",
        data={"username": "admin", "password": "admin"},
    )

    assert response.status_code == 400


def test_csrf_token_from_login_page_is_accepted(app):
    app.config["CSRF_ENABLED"] = True
    test_client = app.test_client()

    page = test_client.get("/login").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)

    response = test_client.post(
        "/login",
        data={"username": "admin", "password": "admin", "csrf_token": token},
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/"
