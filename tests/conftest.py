"""Спільні фікстури pytest: SQLite, TestClient, моки Redis та email."""

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-secret-key-for-homework-14"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"

from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

TEST_ENGINE = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)

import app.database as database_module

database_module.engine = TEST_ENGINE
database_module.SessionLocal = TestingSessionLocal

from app.database import Base, get_db
from app.limiter import limiter
from app.main import app
from app.models import Contact, User


def _noop_rate_limit(*_args, **_kwargs):
    def decorator(func):
        return func

    return decorator


@pytest.fixture(scope="session", autouse=True)
def _create_tables() -> Generator[None, None, None]:
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)


@pytest.fixture(autouse=True)
def _disable_rate_limiter() -> Generator[None, None, None]:
    with patch.object(limiter, "limit", _noop_rate_limit):
        yield


@pytest.fixture(autouse=True)
def _mock_redis() -> Generator[MagicMock, None, None]:
    with patch("app.services.cache.redis_client") as mock_redis:
        store: dict[str, str] = {}
        mock_redis.get.side_effect = lambda key: store.get(key)
        mock_redis.setex.side_effect = lambda key, _ttl, value: store.update({key: value})
        mock_redis.delete.side_effect = lambda key: store.pop(key, None)
        yield mock_redis


@pytest.fixture(autouse=True)
def _mock_send_email() -> Generator[None, None, None]:
    with patch("app.routers.auth.send_email"):
        yield


@pytest.fixture
def db() -> Generator[Session, None, None]:
    session = TestingSessionLocal()
    yield session
    session.rollback()
    session.query(Contact).delete()
    session.query(User).delete()
    session.commit()
    session.close()


@pytest.fixture
def client(db: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def verified_user(client: TestClient, db: Session) -> dict:
    """Зареєстрований і верифікований користувач з access-токеном."""
    email = "pytest@example.com"
    password = "secret12"
    reg = client.post(
        "/auth/register",
        json={"email": email, "password": password},
    )
    assert reg.status_code == 201
    user_id = reg.json()["id"]

    user = db.query(User).filter(User.id == user_id).first()
    assert user is not None
    user.is_verified = True
    db.commit()

    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    tokens = login.json()
    return {
        "email": email,
        "password": password,
        "access_token": tokens["access_token"],
        "refresh_token": tokens["refresh_token"],
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
    }
