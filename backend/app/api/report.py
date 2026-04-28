"""
GET /api/v1/report/{audit_id}
  Generate and stream a PDF audit report for a completed audit.
  Returns application/pdf with Content-Disposition: attachment.
"""
from __future__ import annotations

import io
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.services import firestore_service
from app.services.report_service import generate_pdf

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/report/{audit_id}")
def download_report(audit_id: str):
    """Stream a branded PDF report for a completed audit."""
    record = firestore_service.get_audit(audit_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Audit '{audit_id}' not found.")

    results = record.get('results')
    if not results or record.get('status') != 'completed':
        raise HTTPException(
            status_code=409,
            detail=(
                f"Audit '{audit_id}' status is '{record.get('status', 'unknown')}'. "
                "Report requires a completed analysis."
            ),
        )

    try:
        pdf_bytes = generate_pdf(record, results)
    except Exception as exc:
        logger.error(f"PDF generation failed for {audit_id}: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Report generation failed: {exc}") from exc

    short_id = audit_id[:8]
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="fairlens_report_{short_id}.pdf"'},
    )
