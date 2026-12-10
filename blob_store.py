"""Vercel Blob storage helpers, backed by the official `vercel-blob` Python SDK.

Serverless functions have no persistent disk between invocations, so every piece of
generated output (manifest, scripts, audio, captions, video, QR codes) lives in Vercel
Blob under the `issues/<issue_key>/...` prefix instead of the local `work/` folder.
Endpoints pull what they need into a scratch directory under /tmp, run the existing
(unmodified) pipeline functions against it, then push the results back here.

The SDK resolves credentials itself (OIDC when the store is connected to the project,
falling back to BLOB_READ_WRITE_TOKEN) -- no token handling needed here. `access` must
match the store's access mode (chosen when the store was created and fixed afterwards);
set BLOB_ACCESS_MODE=private if the store was created as private, otherwise it defaults
to public.

For local development (no Vercel Blob credentials and not running on Vercel), this
transparently falls back to storing the same `issues/<issue_key>/...` tree under a
local `work/_blob_store/` folder on disk instead, so nothing needs to be deployed or
configured to run the app locally.
"""
from __future__ import annotations

import os
from pathlib import Path

USE_BLOB = bool(os.environ.get("BLOB_READ_WRITE_TOKEN")) or bool(os.environ.get("VERCEL"))

if USE_BLOB:
    from vercel.blob import sync as blob

    ACCESS = os.environ.get("BLOB_ACCESS_MODE", "public")
else:
    _LOCAL_ROOT = Path(os.environ.get("BLOB_LOCAL_DIR", "work/_blob_store"))


def put_bytes(pathname: str, data: bytes, content_type: str | None = None) -> str:
    """Upload bytes to a stable pathname, overwriting any existing blob there."""
    if not USE_BLOB:
        target = _LOCAL_ROOT / pathname
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target.resolve().as_uri()
    result = blob.put_blob(
        pathname, data, access=ACCESS, content_type=content_type, allow_overwrite=True,
    )
    return result.url


def put_file(local_path: Path, pathname: str) -> str:
    return put_bytes(pathname, local_path.read_bytes())


def get_bytes(pathname: str) -> bytes | None:
    if not USE_BLOB:
        target = _LOCAL_ROOT / pathname
        return target.read_bytes() if target.is_file() else None
    try:
        return blob.get_blob(pathname, access=ACCESS).body
    except blob.BlobNotFoundError:
        return None


def get_file(pathname: str, local_path: Path) -> bool:
    data = get_bytes(pathname)
    if data is None:
        return False
    local_path.parent.mkdir(parents=True, exist_ok=True)
    local_path.write_bytes(data)
    return True


def list_prefix(prefix: str) -> dict[str, str]:
    """Return {pathname: url} for every blob under prefix."""
    if not USE_BLOB:
        root = _LOCAL_ROOT / prefix
        if not root.is_dir():
            return {}
        return {
            f"{prefix}{path.relative_to(root).as_posix()}": path.resolve().as_uri()
            for path in root.rglob("*")
            if path.is_file()
        }
    return {item.pathname: item.url for item in blob.query_blobs(prefix=prefix)}


def delete_prefix(prefix: str) -> None:
    if not USE_BLOB:
        import shutil

        root = _LOCAL_ROOT / prefix
        if root.is_dir():
            shutil.rmtree(root)
        return
    pathnames = list(list_prefix(prefix).keys())
    if pathnames:
        blob.delete_blob(pathnames)


def download_prefix_to_dir(prefix: str, local_dir: Path) -> None:
    """Mirror every blob under prefix into local_dir, preserving the relative path."""
    local_dir.mkdir(parents=True, exist_ok=True)
    for pathname in list_prefix(prefix):
        relative = pathname[len(prefix):].lstrip("/")
        if not relative:
            continue
        data = get_bytes(pathname)
        if data is None:
            continue
        target = local_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def upload_dir_to_prefix(local_dir: Path, prefix: str, subdirs: tuple[str, ...] | None = None) -> None:
    """Upload every file under local_dir to prefix, preserving the relative path.

    When subdirs is given, only files under those top-level subdirectories (plus files
    directly in local_dir) are uploaded, to avoid re-uploading unrelated article output.
    """
    if not local_dir.exists():
        return
    for path in local_dir.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(local_dir)
        if subdirs is not None and len(relative.parts) > 1 and relative.parts[0] not in subdirs:
            continue
        put_file(path, f"{prefix}{relative.as_posix()}")
