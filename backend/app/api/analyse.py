"""
POST /api/v1/analyse
  Triggers the full bias-analysis pipeline for a previously uploaded model.
  Runs the pipeline in a FastAPI BackgroundTask so the HTTP response is
  immediate (202 Accepted) and the client polls Firestore for status updates.

GET /api/v1/analyse/{audit_id}
  Returns the stored AnalysisResult for a completed audit (read from Firestore).
"""
from __future__ import annotations

import logging
import math

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

from app.models.schemas import AnalysisResult, DomainType
from app.services import firestore_service
from app.services.pipeline import run_analysis

router = APIRouter()
logger = logging.getLogger(__name__)


def _sanitize(obj):
    """Recursively replace inf/nan floats so json.dumps never raises."""
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


class AnalyseRequest(BaseModel):
    audit_id: str
    domain: DomainType


class AnalyseAccepted(BaseModel):
    audit_id: str
    status: str
    message: str


def _background_run(audit_id: str) -> None:
    try:
        run_analysis(audit_id)
    except Exception as exc:
        # Already persisted to Firestore inside run_analysis; just log here.
        logger.error(f"Background analysis failed for {audit_id}: {exc}")


@router.post("/analyse", response_model=AnalyseAccepted, status_code=202)
async def trigger_analysis(req: AnalyseRequest, background_tasks: BackgroundTasks):
    """
    Accepts the request immediately and runs the pipeline in the background.
    Poll GET /api/v1/analyse/{audit_id} or listen on Firestore for results.
    """
    record = firestore_service.get_audit(req.audit_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Audit '{req.audit_id}' not found.")
    if record["status"] in ("processing", "completed"):
        raise HTTPException(
            status_code=409,
            detail=f"Audit '{req.audit_id}' is already {record['status']}.",
        )

    background_tasks.add_task(_background_run, req.audit_id)

    return AnalyseAccepted(
        audit_id=req.audit_id,
        status="processing",
        message="Analysis started. Poll this endpoint or listen on Firestore for results.",
    )


@router.get("/analyse/{audit_id}")
async def get_analysis(audit_id: str):
    """
    Returns the current state of an audit.
    - pending / processing → returns status dict
    - completed            → returns full AnalysisResult
    - failed               → returns error detail
    """
    record = firestore_service.get_audit(audit_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Audit '{audit_id}' not found.")

    status = record.get("status")

    if status == "completed" and record.get("results"):
        return _sanitize(record["results"])

    if status == "failed":
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {record.get('error', 'unknown error')}",
        )

    return {"audit_id": audit_id, "status": status}
