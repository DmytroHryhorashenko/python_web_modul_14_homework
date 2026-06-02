import cloudinary
import cloudinary.uploader

from app.config import settings

cloudinary.config(
    cloud_name=settings.cloudinary_cloud_name,
    api_key=settings.cloudinary_api_key,
    api_secret=settings.cloudinary_api_secret,
    secure=True,
)


def upload_avatar(file_bytes: bytes, filename: str, user_id: int) -> str:
    result = cloudinary.uploader.upload(
        file_bytes,
        public_id=f"contacts-api/avatars/user-{user_id}",
        overwrite=True,
        resource_type="image",
        filename=filename,
    )
    return result["secure_url"]
