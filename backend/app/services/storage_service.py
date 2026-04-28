"""
Firebase Storage operations for model and dataset files.

Path convention
---------------
  models/{audit_id}/{filename}      ← uploaded model file
  datasets/{audit_id}/dataset.csv   ← uploaded CSV (optional)

Auto-delete is enforced by the Cloud Function in Task 18, which reads the
upload_time metadata field and deletes blobs older than FILE_AUTO_DELETE_HOURS.
"""
from __future__ import annotations

import io
from datetime import datetime, timezone

from app.core.firebase import get_bucket


def upload_model(audit_id: str, filename: str, data: bytes) -> str:
    """
    Upload *data* to Storage and return the blob path.
    Stores upload_time in custom metadata so the cleanup Cloud Function
    can enforce FILE_AUTO_DELETE_HOURS without a separate Firestore query.
    """
    bucket = get_bucket()
    path = f"models/{audit_id}/{filename}"
    blob = bucket.blob(path)
    blob.metadata = {"upload_time": datetime.now(timezone.utc).isoformat(), "audit_id": audit_id}
    blob.upload_from_file(io.BytesIO(data), content_type="application/octet-stream")
    return path


def upload_dataset(audit_id: str, data: bytes) -> str:
    """Upload a CSV dataset and return its blob path."""
    bucket = get_bucket()
    path = f"datasets/{audit_id}/dataset.csv"
    blob = bucket.blob(path)
    blob.metadata = {"upload_time": datetime.now(timezone.utc).isoformat(), "audit_id": audit_id}
    blob.upload_from_file(io.BytesIO(data), content_type="text/csv")
    return path


def download_bytes(blob_path: str) -> bytes:
    """Download a blob and return its raw bytes."""
    bucket = get_bucket()
    blob = bucket.blob(blob_path)
    return blob.download_as_bytes()


def delete_blob(blob_path: str) -> None:
    """Delete a single blob. Silently skips if it no longer exists."""
    try:
        bucket = get_bucket()
        bucket.blob(blob_path).delete()
    except Exception:
        pass


def delete_audit_files(audit_id: str) -> None:
    """Delete every blob under models/{audit_id}/ and datasets/{audit_id}/."""
    bucket = get_bucket()
    for prefix in (f"models/{audit_id}/", f"datasets/{audit_id}/"):
        for blob in bucket.list_blobs(prefix=prefix):
            blob.delete()
