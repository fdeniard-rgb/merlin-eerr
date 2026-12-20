"""Google Cloud Storage helper — optional, graceful fallback when unavailable."""
import os
import tempfile
import logging
from pathlib import Path

BUCKET = os.environ.get('GCS_BUCKET', 'merlin-eerr-storage')
_client = None


def _get():
    global _client
    if _client is None:
        try:
            from google.cloud import storage  # noqa: PLC0415
            _client = storage.Client()
            logging.info(f'[GCS] connected — bucket={BUCKET}')
        except Exception as e:
            logging.warning(f'[GCS] unavailable (local-only mode): {e}')
            _client = False
    return _client or None


def enabled() -> bool:
    return _get() is not None


def upload_bytes(data: bytes, gcs_path: str, content_type: str = 'application/octet-stream') -> bool:
    c = _get()
    if not c:
        return False
    try:
        c.bucket(BUCKET).blob(gcs_path).upload_from_string(data, content_type=content_type)
        logging.info(f'[GCS] uploaded bytes → {gcs_path}')
        return True
    except Exception as e:
        logging.warning(f'[GCS] upload_bytes failed {gcs_path}: {e}')
        return False


def upload_file(local_path: str, gcs_path: str) -> bool:
    c = _get()
    if not c:
        return False
    try:
        c.bucket(BUCKET).blob(gcs_path).upload_from_filename(local_path)
        logging.info(f'[GCS] uploaded file {local_path} → {gcs_path}')
        return True
    except Exception as e:
        logging.warning(f'[GCS] upload_file failed {gcs_path}: {e}')
        return False


def download_to_temp(gcs_path: str) -> 'str | None':
    """Download GCS object to a temp file. Returns local path or None. Caller must delete."""
    c = _get()
    if not c:
        return None
    try:
        blob = c.bucket(BUCKET).blob(gcs_path)
        if not blob.exists():
            return None
        suffix = Path(gcs_path).suffix or '.tmp'
        fd, tmp = tempfile.mkstemp(suffix=suffix)
        os.close(fd)
        blob.download_to_filename(tmp)
        logging.info(f'[GCS] downloaded {gcs_path} → {tmp}')
        return tmp
    except Exception as e:
        logging.warning(f'[GCS] download_to_temp failed {gcs_path}: {e}')
        return None


def download_bytes(gcs_path: str) -> 'bytes | None':
    """Download GCS object and return raw bytes, or None on error."""
    c = _get()
    if not c:
        return None
    try:
        blob = c.bucket(BUCKET).blob(gcs_path)
        if not blob.exists():
            return None
        return blob.download_as_bytes()
    except Exception as e:
        logging.warning(f'[GCS] download_bytes failed {gcs_path}: {e}')
        return None


def list_files(prefix: str) -> list:
    """List all blobs under prefix. Returns list of dicts: {name, size, updated}."""
    c = _get()
    if not c:
        return []
    try:
        blobs = c.bucket(BUCKET).list_blobs(prefix=prefix)
        return [
            {
                'name': b.name,
                'size': b.size or 0,
                'updated': b.updated.isoformat() if b.updated else '',
                'content_type': b.content_type or '',
            }
            for b in blobs
        ]
    except Exception as e:
        logging.warning(f'[GCS] list_files failed prefix={prefix}: {e}')
        return []


def delete_file(gcs_path: str) -> bool:
    c = _get()
    if not c:
        return False
    try:
        c.bucket(BUCKET).blob(gcs_path).delete()
        return True
    except Exception as e:
        logging.warning(f'[GCS] delete_file failed {gcs_path}: {e}')
        return False


def local_to_gcs_path(local_path: str, datos_root: str) -> str:
    """Convert a local datos/ path to a GCS key.
    e.g. /app/datos/AR/01-2026-BP.pdf → AR/01-2026-BP.pdf
    """
    try:
        rel = Path(local_path).relative_to(datos_root)
        return str(rel).replace('\\', '/')
    except ValueError:
        return Path(local_path).name


def resolve(local_path: str, datos_root: str) -> 'tuple[str, bool]':
    """Return (resolved_path, is_temp).
    If local file exists → (local_path, False).
    If not, try GCS → (temp_path, True). Caller must delete temp.
    If not found anywhere → (local_path, False) so caller can handle missing file normally.
    """
    if os.path.exists(local_path):
        return local_path, False
    gcs_key = local_to_gcs_path(local_path, datos_root)
    tmp = download_to_temp(gcs_key)
    if tmp:
        return tmp, True
    return local_path, False
