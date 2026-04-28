"""
POST /api/v1/upload
  Accepts a model file (required) and an optional CSV dataset.
  Validates extension and size, stores in Firebase Storage,
  creates a pending Firestore audit record, returns audit_id.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.core.config import get_settings
from app.models.schemas import DomainType, UploadResponse, ColumnConfig
from app.services import storage_service, firestore_service

router = APIRouter()


def _validate_extension(filename: str) -> None:
    ext = Path(filename).suffix.lstrip(".").lower()
    allowed = get_settings().allowed_extensions
    if ext not in allowed:
        raise HTTPException(
            status_code=422,
            detail=f"File type '.{ext}' is not allowed. Accepted: {', '.join(allowed)}",
        )


def _validate_size(data: bytes, filename: str) -> None:
    max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"'{filename}' is {len(data) // (1024*1024)} MB — "
                f"max allowed is {get_settings().max_upload_size_mb} MB."
            ),
        )


@router.post("/upload", response_model=UploadResponse)
async def upload_model(
    domain: str = Form(..., description="'job' or 'loan'"),
    model_file: UploadFile = File(..., description="Trained model file (.pkl .h5 .pt .pth .json .ubj)"),
    dataset_file: UploadFile = File(None, description="Optional CSV dataset for bias evaluation"),
    protected_col: str = Form(None, description="Column name for gender/protected attribute"),
    label_col: str = Form(None, description="Column name for outcome/label"),
    privileged_value: int = Form(1, description="Numeric value that means male/privileged"),
    unprivileged_value: int = Form(0, description="Numeric value that means female/unprivileged"),
):
    # ── Validate domain ───────────────────────────────────────────────────────
    try:
        domain_enum = DomainType(domain)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"domain must be 'job' or 'loan', got '{domain}'.")

    # ── Read + validate model file ────────────────────────────────────────────
    model_data = await model_file.read()
    _validate_extension(model_file.filename)
    _validate_size(model_data, model_file.filename)

    # ── Read + validate optional dataset ─────────────────────────────────────
    dataset_data: bytes | None = None
    if dataset_file and dataset_file.filename:
        dataset_data = await dataset_file.read()
        if not dataset_file.filename.lower().endswith(".csv"):
            raise HTTPException(status_code=422, detail="dataset_file must be a .csv file.")
        _validate_size(dataset_data, dataset_file.filename)

    # ── Generate audit ID and upload to Firebase Storage ─────────────────────
    audit_id = str(uuid.uuid4())

    model_path = storage_service.upload_model(audit_id, model_file.filename, model_data)

    dataset_path: str | None = None
    if dataset_data:
        dataset_path = storage_service.upload_dataset(audit_id, dataset_data)

    # ── Build column config (only relevant when user uploads their own CSV) ──
    column_config = None
    if dataset_data and protected_col and label_col:
        column_config = ColumnConfig(
            protected_col=protected_col,
            label_col=label_col,
            privileged_value=privileged_value,
            unprivileged_value=unprivileged_value,
        ).model_dump()

    # ── Create pending Firestore record ───────────────────────────────────────
    firestore_service.create_audit(
        audit_id=audit_id,
        domain=domain_enum.value,
        filename=model_file.filename,
        model_storage_path=model_path,
        dataset_storage_path=dataset_path,
        column_config=column_config,
    )

    return UploadResponse(
        file_id=audit_id,
        domain=domain_enum,
        filename=model_file.filename,
        message=(
            f"Model uploaded successfully. "
            f"{'Dataset attached. ' if dataset_path else ''}"
            f"Use file_id '{audit_id}' to trigger analysis."
        ),
    )
