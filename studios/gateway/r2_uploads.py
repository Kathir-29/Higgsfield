"""Studio files are kept in your library. A "key" is the file's name behind a fixed prefix."""

from __future__ import annotations

from pathlib import Path

import library

ELEMENTS_PREFIX = "elements-media/"
ELEMENTS_URL_TTL_SECONDS = 3600
MAX_UPLOAD_BYTES_BY_PREFIX = {"image/": 20 * 1024 * 1024, "audio/": 20 * 1024 * 1024, "video/": 50 * 1024 * 1024}


def _save(content: bytes, filename: str, content_type: str) -> str:
    ext = Path(filename or "").suffix.lstrip(".").lower()
    return library.save_file(content, content_type or "", ext if ext in library.TYPES else "bin")


def upload_element_asset(content: bytes, filename: str, content_type: str) -> str:
    return ELEMENTS_PREFIX + _save(content, filename, content_type).rsplit("/", 1)[-1]


upload_studio_asset = upload_element_asset


def upload_generated_media(content: bytes, filename: str, content_type: str) -> tuple[str, str]:
    key = upload_element_asset(content, filename, content_type)
    return key, presigned_url_for_key(key)


upload_generated_video = upload_generated_media


def upload_bytes(content: bytes, filename: str, content_type: str, stable: bool = False) -> str:
    return _save(content, filename, content_type)


def presigned_url_for_key(key: str, expires_in: int = 0) -> str:
    return "/files/" + key.rsplit("/", 1)[-1]
