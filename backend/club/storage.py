from pathlib import Path
from uuid import uuid4

import cloudinary
import cloudinary.exceptions
import cloudinary.uploader
import requests
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class CloudinaryPrivateStorage(Storage):
    is_cloudinary_private = True

    def __init__(self):
        cloudinary.config(secure=True)

    def _save(self, name, content):
        suffix = Path(name).suffix.lower()
        resource_type = "video" if suffix in {".mp4", ".mov", ".webm"} else "image"
        folder = Path(name).parts[0] if Path(name).parts else "uploads"
        try:
            result = cloudinary.uploader.upload(
                content,
                folder=f"altair/{folder}",
                public_id=uuid4().hex,
                resource_type=resource_type,
                type="authenticated",
                overwrite=False,
                use_filename=False,
                unique_filename=False,
            )
        except cloudinary.exceptions.Error as exc:
            raise OSError("Cloudinary rejected the upload.") from exc
        return f"{result['public_id']}.{result.get('format') or suffix.lstrip('.')}"

    def _open(self, name, mode="rb"):
        url = self.private_url(name)
        response = None
        try:
            response = requests.get(url, stream=True, timeout=(5, 30))
            response.raise_for_status()
            response.raw.decode_content = True
            return response.raw
        except requests.RequestException as exc:
            if response is not None:
                response.close()
            raise OSError("Cloudinary asset could not be retrieved.") from exc

    def private_url(self, name, thumbnail=False):
        suffix = Path(name).suffix.lstrip(".")
        public_id = name[: -(len(suffix) + 1)] if suffix else name
        resource_type = "video" if suffix.lower() in {"mp4", "mov", "webm"} else "image"
        options = {
            "resource_type": resource_type,
            "type": "authenticated",
            "secure": True,
            "sign_url": True,
        }
        if suffix:
            options["format"] = suffix
        if thumbnail and resource_type == "image":
            options["transformation"] = [
                {"width": 1200, "height": 900, "crop": "limit", "quality": "auto", "fetch_format": "auto"}
            ]
        url, _ = cloudinary.utils.cloudinary_url(public_id, **options)
        return url

    def open_variant(self, name, thumbnail=False):
        if not thumbnail:
            return self.open(name, "rb")
        url = self.private_url(name, thumbnail=True)
        response = None
        try:
            response = requests.get(url, stream=True, timeout=(5, 30))
            response.raise_for_status()
            response.raw.decode_content = True
            return response.raw
        except requests.RequestException as exc:
            if response is not None:
                response.close()
            raise OSError("Cloudinary thumbnail could not be retrieved.") from exc

    def exists(self, name):
        return False

    def delete(self, name):
        suffix = Path(name).suffix
        public_id = name[: -len(suffix)] if suffix else name
        resource_type = "video" if suffix.lower() in {".mp4", ".mov", ".webm"} else "image"
        try:
            cloudinary.uploader.destroy(public_id, resource_type=resource_type, type="authenticated")
        except cloudinary.exceptions.Error as exc:
            raise OSError("Cloudinary asset could not be deleted.") from exc
