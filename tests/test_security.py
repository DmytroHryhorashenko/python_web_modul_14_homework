"""Тести модуля app.security."""

from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jose import jwt

from app.config import settings
from app.models import User
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    hash_refresh_token,
    make_sha256_hash,
    verify_password,
)


def test_password_hashing():
    hashed = hash_password("secret")
    assert verify_password("secret", hashed)
    assert not verify_password("wrong", hashed)


def test_make_sha256_and_refresh_hash():
    assert make_sha256_hash("token") == hash_refresh_token("token")


def test_create_and_decode_tokens():
    user = User(id=1, email="a@b.com", hashed_password="x", is_verified=True)
    assert decode_token(create_access_token(user=user))["type"] == "access"
    assert decode_token(create_refresh_token(user=user))["type"] == "refresh"


def test_decode_invalid_token():
    with pytest.raises(HTTPException):
        decode_token("not-a-jwt")


def test_get_current_user_from_cache(db):
    user = User(id=99, email="cached@example.com", hashed_password="", is_verified=True)
    token = create_access_token(user=user)
    with patch("app.security.get_cached_user") as mock_cache:
        mock_cache.return_value = {
            "id": 99,
            "email": "cached@example.com",
            "is_verified": True,
            "avatar_url": None,
        }
        result = get_current_user(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=token),
            db,
        )
    assert result.email == "cached@example.com"


def test_get_current_user_errors(db):
    with pytest.raises(HTTPException):
        get_current_user(None, db)

    bad_type = jwt.encode(
        {"sub": "1", "type": "refresh", "exp": 9999999999},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(HTTPException):
        get_current_user(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=bad_type),
            db,
        )

    no_sub = jwt.encode(
        {"type": "access", "exp": 9999999999},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(HTTPException):
        get_current_user(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=no_sub),
            db,
        )

    valid = create_access_token(
        user=User(id=8888, email="ghost@example.com", hashed_password="x", is_verified=True)
    )
    with patch("app.security.get_cached_user", return_value=None):
        with pytest.raises(HTTPException) as exc:
            get_current_user(
                HTTPAuthorizationCredentials(scheme="Bearer", credentials=valid),
                db,
            )
        assert exc.value.detail == "User not found"
