"""
POST /api/v1/cleanup
  Finds all audits older than FILE_AUTO_DELETE_HOURS, removes their Storage
  files, and deletes the Firestore records.

  Protected by X-Cleanup-Secret header.  Set CLEANUP_SECRET in .env.
  If CLEANUP_SECRET is empty the endpoint is open (dev / no-auth mode).

  Deploy Cloud Scheduler to call this every 30 minutes:
    see deploy/cloud_scheduler.yaml
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException

from app.core.config import get_settings
from app.services.cleanup_service import run_cleanup

router = APIRouter()


def _require_secret(x_cleanup_secret: Optional[str] = Header(None)) -> None:
    secret = get_settings().cleanup_secret
    if secret and x_cleanup_secret != secret:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Cleanup-Secret.")


@router.post("/cleanup")
async def trigger_cleanup(_: None = Depends(_require_secret)):
    """Delete Storage files and Firestore docs for audits older than FILE_AUTO_DELETE_HOURS."""
    return run_cleanup()
