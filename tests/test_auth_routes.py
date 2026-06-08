"""Тести маршрутів /auth."""

from unittest.mock import patch

import pytest
from jose import jwt

from app.config import settings


def test_register_and_conflict(client):
    payload = {"email": "new@example.com", "password": "secret12"}
    assert client.post("/auth/register", json=payload).status_code == 201
    assert client.post("/auth/register", json=payload).status_code == 409


def test_login_unverified_forbidden(client):
    client.post("/auth/register", json={"email": "u@t.com", "password": "secret12"})
    login = client.post("/auth/login", json={"email": "u@t.com", "password": "secret12"})
    assert login.status_code == 403


def test_login_wrong_password(client, verified_user):
    login = client.post(
        "/auth/login",
        json={"email": verified_user["email"], "password": "wrong-password"},
    )
    assert login.status_code == 401


def test_login_and_me(client, verified_user):
    me = client.get("/auth/me", headers=verified_user["headers"])
    assert me.status_code == 200
    assert me.json()["email"] == verified_user["email"]


def test_refresh_tokens(client, verified_user):
    refresh = client.post(
        "/auth/refresh",
        json={"refresh_token": verified_user["refresh_token"]},
    )
    assert refresh.status_code == 200


def test_refresh_invalid_type(client, verified_user):
    bad = jwt.encode(
        {"sub": "1", "type": "access", "exp": 9999999999},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert client.post("/auth/refresh", json={"refresh_token": bad}).status_code == 401


def test_verify_email(client, db):
    client.post("/auth/register", json={"email": "verify@example.com", "password": "secret12"})
    from app.models import User

    user = db.query(User).filter(User.email == "verify@example.com").first()
    ok = client.post("/auth/verify-email", json={"token": user.verification_token})
    assert ok.status_code == 200
    assert client.post("/auth/verify-email", json={"token": "wrong"}).status_code == 400


def test_resend_verification(client, db):
    client.post("/auth/register", json={"email": "resend@example.com", "password": "secret12"})
    assert client.post(
        "/auth/resend-verification", json={"email": "resend@example.com"}
    ).status_code == 200

    from app.models import User

    user = db.query(User).filter(User.email == "resend@example.com").first()
    user.is_verified = True
    db.commit()
    resp = client.post(
        "/auth/resend-verification", json={"email": "resend@example.com"}
    )
    assert "already verified" in resp.json()["message"].lower()
    assert client.post(
        "/auth/resend-verification", json={"email": "ghost@example.com"}
    ).status_code == 404


def test_password_reset_flow(client, db, verified_user):
    assert client.post(
        "/auth/password-reset/request", json={"email": verified_user["email"]}
    ).status_code == 200

    from app import crud

    user = crud.get_user_by_email(db, verified_user["email"])
    token = crud.set_reset_token(db, user)
    assert client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "new_password": "newsecret99"},
    ).status_code == 200


def test_password_reset_invalid_token(client):
    resp = client.post(
        "/auth/password-reset/confirm",
        json={"token": "bad", "new_password": "newsecret99"},
    )
    assert resp.status_code == 400


def test_update_avatar(client, verified_user):
    with patch("app.routers.auth.upload_avatar") as mock_upload:
        mock_upload.return_value = "https://cdn.test/avatar.png"
        resp = client.patch(
            "/auth/avatar",
            headers=verified_user["headers"],
            files={"file": ("avatar.png", b"image-bytes", "image/png")},
        )
    assert resp.status_code == 200
    assert resp.json()["avatar_url"] == "https://cdn.test/avatar.png"


def test_resend_without_token(client, db):
    client.post("/auth/register", json={"email": "notoken@example.com", "password": "secret12"})
    from app.models import User

    user = db.query(User).filter(User.email == "notoken@example.com").first()
    user.is_verified = False
    user.verification_token = None
    db.commit()
    resp = client.post(
        "/auth/resend-verification", json={"email": "notoken@example.com"}
    )
    assert resp.status_code == 400


def test_refresh_missing_sub(client):
    token = jwt.encode(
        {"type": "refresh", "exp": 9999999999},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert client.post("/auth/refresh", json={"refresh_token": token}).status_code == 401


def test_me_from_database(client, verified_user):
    from app.services import cache

    me = client.get("/auth/me", headers=verified_user["headers"])
    cache.clear_cached_user(me.json()["id"])
    assert client.get("/auth/me", headers=verified_user["headers"]).status_code == 200


def test_refresh_invalid_refresh_token(client, verified_user, db):
    from app.models import User

    user = db.query(User).filter(User.email == verified_user["email"]).first()
    user.refresh_token_hash = None
    db.commit()
    resp = client.post(
        "/auth/refresh",
        json={"refresh_token": verified_user["refresh_token"]},
    )
    assert resp.status_code == 401


def test_verify_email_get(client, db):
    client.post("/auth/register", json={"email": "get@example.com", "password": "secret12"})
    from app.models import User

    user = db.query(User).filter(User.email == "get@example.com").first()
    resp = client.get("/auth/verify-email", params={"token": user.verification_token})
    assert resp.status_code == 200
    assert "підтверджено" in resp.text.lower()
    assert client.get("/auth/verify-email", params={"token": "bad"}).status_code == 400


def test_password_reset_html_flow(client, db, verified_user):
    from app import crud

    user = crud.get_user_by_email(db, verified_user["email"])
    token = crud.set_reset_token(db, user)

    form = client.get("/auth/password-reset/confirm", params={"token": token})
    assert form.status_code == 200
    assert "Новий пароль" in form.text

    ok = client.post(
        "/auth/password-reset/confirm",
        data={"token": token, "new_password": "htmlpass99"},
    )
    assert ok.status_code == 200
    assert "успішно" in ok.text.lower()

    bad_form = client.post("/auth/password-reset/confirm", data={"token": ""})
    assert bad_form.status_code == 400

    bad_token = client.post(
        "/auth/password-reset/confirm",
        data={"token": "invalid", "new_password": "htmlpass99"},
    )
    assert bad_token.status_code == 400


def test_update_avatar_empty_file(client, verified_user):
    resp = client.patch(
        "/auth/avatar",
        headers=verified_user["headers"],
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert resp.status_code == 400
