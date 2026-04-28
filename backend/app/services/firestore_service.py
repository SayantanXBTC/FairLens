"""
Firestore CRUD for audit records.

Document structure (collection: audits)
----------------------------------------
{
  audit_id            : str   (== document ID)
  domain              : "job" | "loan"
  filename            : str
  status              : "pending" | "processing" | "completed" | "failed"
  model_storage_path  : str
  dataset_storage_path: str | None
  user_id             : str | None   (Firebase Auth UID — None in dev/demo mode)
  created_at          : timestamp
  completed_at        : timestamp | None
  results             : dict | None  (AnalysisResult payload)
  error               : str | None
}
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from google.cloud.firestore_v1 import SERVER_TIMESTAMP

from app.core.firebase import get_db
from app.core.config import get_settings


def _col():
    return get_db().collection(get_settings().firestore_collection)


# ── Create ────────────────────────────────────────────────────────────────────

def create_audit(
    audit_id: str,
    domain: str,
    filename: str,
    model_storage_path: str,
    dataset_storage_path: Optional[str] = None,
    column_config: Optional[dict] = None,
    user_id: Optional[str] = None,
) -> dict:
    doc = {
        "audit_id": audit_id,
        "domain": domain,
        "filename": filename,
        "status": "pending",
        "model_storage_path": model_storage_path,
        "dataset_storage_path": dataset_storage_path,
        "column_config": column_config,
        "user_id": user_id,
        "created_at": SERVER_TIMESTAMP,
        "completed_at": None,
        "results": None,
        "error": None,
    }
    _col().document(audit_id).set(doc)
    return doc


# ── Read ──────────────────────────────────────────────────────────────────────

def get_audit(audit_id: str) -> Optional[dict]:
    snap = _col().document(audit_id).get()
    return snap.to_dict() if snap.exists else None


def list_audits(user_id: str, domain: Optional[str] = None, limit: int = 50) -> list[dict]:
    q = _col().where("user_id", "==", user_id).order_by(
        "created_at", direction="DESCENDING"
    ).limit(limit)
    if domain:
        q = q.where("domain", "==", domain)
    return [s.to_dict() for s in q.stream()]


def list_all_audits(domain: Optional[str] = None, limit: int = 50) -> list[dict]:
    """List all audits regardless of user (used in demo / no-auth mode)."""
    q = _col().order_by("created_at", direction="DESCENDING").limit(limit)
    docs = [s.to_dict() for s in q.stream()]
    if domain:
        docs = [d for d in docs if d.get("domain") == domain]
    return docs


def list_expired_audits(cutoff: datetime, limit: int = 200) -> list[dict]:
    """Return audits whose created_at is before *cutoff* (for cleanup)."""
    q = _col().where("created_at", "<", cutoff).limit(limit)
    return [s.to_dict() for s in q.stream()]


# ── Delete ────────────────────────────────────────────────────────────────────

def delete_audit(audit_id: str) -> None:
    """Permanently remove an audit document from Firestore."""
    _col().document(audit_id).delete()


# ── Update ────────────────────────────────────────────────────────────────────

def set_status(audit_id: str, status: str) -> None:
    _col().document(audit_id).update({"status": status})


def save_results(audit_id: str, results: dict) -> None:
    _col().document(audit_id).update({
        "status": "completed",
        "results": results,
        "completed_at": SERVER_TIMESTAMP,
        "error": None,
    })


def save_error(audit_id: str, error: str) -> None:
    _col().document(audit_id).update({
        "status": "failed",
        "error": error,
        "completed_at": SERVER_TIMESTAMP,
    })


def save_mitigation(audit_id: str, mitigation: dict) -> None:
    _col().document(audit_id).update({"mitigation_result": mitigation})
