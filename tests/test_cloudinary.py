"""Тест завантаження аватара на Cloudinary."""

from unittest.mock import patch

from app.services.cloudinary_service import upload_avatar


def test_upload_avatar():
    with patch("app.services.cloudinary_service.cloudinary.uploader.upload") as mock_upload:
        mock_upload.return_value = {"secure_url": "https://cdn.test/avatar.png"}
        url = upload_avatar(b"bytes", "pic.png", user_id=7)
    assert url == "https://cdn.test/avatar.png"
    mock_upload.assert_called_once()
