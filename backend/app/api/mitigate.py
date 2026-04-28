"""
POST /api/v1/mitigate
  Run postprocessing threshold mitigation for a completed audit.
  Returns MitigationResult with before/after BiasMetrics and improvement_pct.
  Runs synchronously (typically 3–8 s) — no background task needed.

GET /api/v1/mitigate/{audit_id}
  Retrieve the stored MitigationResult for an audit (if mitigation was run).
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models.schemas import DomainType, MitigationResult
from app.services import firestore_service
from app.services.mitigation_service import run_mitigation

router = APIRouter()
logger = logging.getLogger(__name__)


class MitigateRequest(BaseModel):
    audit_id: str
    domain: DomainType
    target_di: float = 0.80


@router.post("/mitigate", response_model=MitigationResult)
def trigger_mitigation(req: MitigateRequest):
    """
    Apply threshold-shifting postprocessing to reduce gender bias.
    Requires the audit to be in 'completed' state.
    """
    record = firestore_service.get_audit(req.audit_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Audit '{req.audit_id}' not found.")
    if record["status"] != "completed":
        raise HTTPException(
            status_code=409,
            detail=(
                f"Audit '{req.audit_id}' has status '{record['status']}'. "
                "Mitigation requires a completed analysis."
            ),
        )

    try:
        result = run_mitigation(req.audit_id, target_di=req.target_di)
        return result
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        logger.error(f"Mitigation failed for {req.audit_id}: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Mitigation failed: {exc}") from exc


@router.get("/mitigate/{audit_id}", response_model=MitigationResult)
def get_mitigation(audit_id: str):
    """
    Return the stored MitigationResult for *audit_id*, if mitigation was run.
    """
    record = firestore_service.get_audit(audit_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Audit '{audit_id}' not found.")

    mitigation = record.get("mitigation_result")
    if not mitigation:
        raise HTTPException(
            status_code=404,
            detail=f"No mitigation result found for audit '{audit_id}'. Run POST /api/v1/mitigate first.",
        )

    return mitigation
