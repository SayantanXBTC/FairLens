"""
GET /api/v1/audits          — list all completed / in-progress audits
GET /api/v1/audits?domain=job  — filtered by domain
"""
from __future__ import annotations

from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.services import firestore_service

router = APIRouter()


class AuditSummary(BaseModel):
    audit_id: str
    domain: str
    filename: str
    status: str
    risk_level: Optional[str] = None
    disparate_impact: Optional[float] = None
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@router.get("/audits", response_model=list[AuditSummary])
async def list_audits(domain: Optional[str] = Query(None)):
    """Return a summary list of all audits, newest first."""
    records = firestore_service.list_all_audits(domain=domain)
    summaries = []
    for r in records:
        results = r.get("results") or {}
        bias    = results.get("bias_metrics") or {}
        summaries.append(AuditSummary(
            audit_id         = r["audit_id"],
            domain           = r["domain"],
            filename         = r.get("filename", ""),
            status           = r.get("status", "unknown"),
            risk_level       = results.get("risk_level"),
            disparate_impact = bias.get("disparate_impact"),
            created_at       = r.get("created_at"),
            completed_at     = r.get("completed_at"),
        ))
    return summaries
