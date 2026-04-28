"""
Firebase Admin SDK singleton.
Call init_firebase() once at app startup; all services import get_bucket() / get_db().
Fails gracefully in local dev if serviceAccountKey.json is absent — endpoints that
require Firebase will raise HTTP 503 instead of crashing the whole process.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

_initialized = False
_firebase_error: Optional[str] = None


def init_firebase() -> None:
    global _initialized, _firebase_error
    if _initialized:
        return

    try:
        import firebase_admin
        from firebase_admin import credentials

        from app.core.config import get_settings
        s = get_settings()

        if firebase_admin._apps:
            _initialized = True
            return

        opts = {"storageBucket": s.firebase_storage_bucket}
        if os.path.isfile(s.firebase_credentials_path):
            # Local dev — explicit service-account key
            cred = credentials.Certificate(s.firebase_credentials_path)
            firebase_admin.initialize_app(cred, opts)
        else:
            # Cloud Run / GCP — use Application Default Credentials (ADC)
            firebase_admin.initialize_app(options=opts)
        _initialized = True
        logger.info("Firebase Admin SDK initialised.")

    except Exception as exc:
        _firebase_error = str(exc)
        logger.warning(f"Firebase unavailable — running without storage/firestore: {exc}")


def _require_firebase() -> None:
    if not _initialized:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=503,
            detail=f"Firebase not configured: {_firebase_error or 'call init_firebase() first'}",
        )


def get_bucket():
    _require_firebase()
    from firebase_admin import storage
    return storage.bucket()


def get_db():
    _require_firebase()
    from firebase_admin import firestore
    return firestore.client()
