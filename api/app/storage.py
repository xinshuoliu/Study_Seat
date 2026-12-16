"""Photo storage in a public Supabase Storage bucket, through its REST API."""

import os

import httpx

BUCKET = "photos"


class StorageError(Exception):
    pass


def _base_url() -> str:
    return os.getenv("SUPABASE_URL", "").rstrip("/")


def upload(key: str, data: bytes, content_type: str) -> None:
    secret = os.getenv("SUPABASE_SECRET_KEY")
    if not _base_url() or not secret:
        raise StorageError("Photo storage is not configured")
    try:
        r = httpx.post(
            f"{_base_url()}/storage/v1/object/{BUCKET}/{key}",
            content=data,
            headers={"apikey": secret, "Content-Type": content_type},
            timeout=30,
        )
        r.raise_for_status()
    except httpx.HTTPError as e:
        raise StorageError(f"Upload failed: {e}") from e


def public_url(key: str) -> str:
    return f"{_base_url()}/storage/v1/object/public/{BUCKET}/{key}"
