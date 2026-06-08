"""JWT, хешування паролів і залежність поточного користувача."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.services.cache import get_cached_user, set_cached_user

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Повертає bcrypt-хеш пароля."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Перевіряє пароль проти збереженого хешу."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_token(*, subject: str, token_type: str, expires_delta: timedelta) -> str:
    now = _utcnow()
    payload = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(*, user: User) -> str:
    return create_token(
        subject=str(user.id),
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(*, user: User) -> str:
    return create_token(
        subject=str(user.id),
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def make_sha256_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_refresh_token(refresh_token: str) -> str:
    # Not for password security; used only for token comparison at rest.
    return make_sha256_hash(refresh_token)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Залежність FastAPI: поточний авторизований користувач за Bearer-токеном."""
    if creds is None or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    payload = decode_token(creds.credentials)
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    cached_user = get_cached_user(int(user_id))
    if cached_user:
        return User(
            id=cached_user["id"],
            email=cached_user["email"],
            hashed_password="",
            refresh_token_hash=None,
            is_verified=cached_user.get("is_verified", False),
            avatar_url=cached_user.get("avatar_url"),
            verification_token=None,
            reset_token_hash=None,
        )

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    set_cached_user(
        {
            "id": user.id,
            "email": user.email,
            "is_verified": user.is_verified,
            "avatar_url": user.avatar_url,
        }
    )

    return user

