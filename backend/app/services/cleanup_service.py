"""
Deletes Storage files + Firestore records for audits older than FILE_AUTO_DELETE_HOURS.
Called by POST /api/v1/cleanup, intended to be triggered by Cloud Scheduler.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta

from app.core.config import get_settings
from app.services import firestore_service, storage_service

logger = logging.getLogger(__name__)


def run_cleanup() -> dict:
    settings  = get_settings()
    cutoff    = datetime.now(timezone.utc) - timedelta(hours=settings.file_auto_delete_hours)
    expired   = firestore_service.list_expired_audits(cutoff)
    deleted, failed = 0, 0

    for record in expired:
        audit_id = record.get("audit_id")
        if not audit_id:
            continue
        try:
            storage_service.delete_audit_files(audit_id)
            firestore_service.delete_audit(audit_id)
            deleted += 1
            logger.info("Deleted expired audit %s (created before %s)", audit_id, cutoff.isoformat())
        except Exception as exc:
            failed += 1
            logger.error("Failed to delete audit %s: %s", audit_id, exc)

    logger.info("Cleanup complete — expired: %d, deleted: %d, failed: %d", len(expired), deleted, failed)
    return {
        "cutoff":         cutoff.isoformat(),
        "expired_found":  len(expired),
        "deleted":        deleted,
        "failed":         failed,
    }
