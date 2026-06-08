"""Тести сервісів cache та email."""

from unittest.mock import MagicMock, patch

import redis

from app.services import cache, email_service


def test_cache_roundtrip():
    with patch.object(cache, "redis_client") as mock_redis:
        store: dict[str, str] = {}
        mock_redis.get.side_effect = lambda key: store.get(key)
        mock_redis.setex.side_effect = lambda key, _ttl, val: store.update({key: val})
        mock_redis.delete.side_effect = lambda key: store.pop(key, None)

        cache.set_cached_user({"id": 5, "email": "c@t.com", "is_verified": True})
        assert cache.get_cached_user(5)["email"] == "c@t.com"
        cache.clear_cached_user(5)
        assert cache.get_cached_user(5) is None


def test_cache_redis_errors():
    with patch.object(cache, "redis_client") as mock_redis:
        mock_redis.get.side_effect = redis.RedisError()
        assert cache.get_cached_user(1) is None
        mock_redis.setex.side_effect = redis.RedisError()
        assert cache.set_cached_user({"id": 1}) is None
        mock_redis.delete.side_effect = redis.RedisError()
        assert cache.clear_cached_user(1) is None


def test_send_email_plain_and_tls():
    class FakeSMTP:
        def __init__(self, *_args, **_kwargs):
            self.sent = False

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def login(self, *_args, **_kwargs):
            self.logged_in = True

        def send_message(self, _msg):
            self.sent = True

    with patch("app.services.email_service.settings") as mock_settings:
        mock_settings.smtp_use_tls = False
        mock_settings.smtp_host = "localhost"
        mock_settings.smtp_port = 1025
        mock_settings.smtp_user = ""
        mock_settings.smtp_from_email = "from@test.com"
        with patch("app.services.email_service.smtplib.SMTP", FakeSMTP):
            email_service.send_email(to_email="to@test.com", subject="Hi", body="Hello")

    with patch("app.services.email_service.settings") as mock_settings:
        mock_settings.smtp_use_tls = True
        mock_settings.smtp_host = "smtp.test"
        mock_settings.smtp_port = 465
        mock_settings.smtp_user = "user"
        mock_settings.smtp_password = "pass"
        mock_settings.smtp_from_email = "from@test.com"
        with patch("app.services.email_service.smtplib.SMTP_SSL", FakeSMTP):
            email_service.send_email(to_email="to@test.com", subject="Hi", body="Hello")


def test_get_db_generator():
    from app.database import get_db

    gen = get_db()
    session = next(gen)
    assert session is not None
    gen.close()
