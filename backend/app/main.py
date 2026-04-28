import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import health, upload, domain_config, analyse, mitigate, report, chat, audits, cleanup
from app.core.config import get_settings
from app.core.firebase import init_firebase

_STATIC = Path(__file__).parent.parent / "static"
_STATIC_RESOLVED = _STATIC.resolve()

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.environment == "production" and not settings.cleanup_secret:
        logger.warning(
            "SECURITY: CLEANUP_SECRET is not set — POST /api/v1/cleanup is open to anyone!"
        )
    init_firebase()
    yield


_settings = get_settings()
_cors_origins = [_settings.cors_origin] if _settings.cors_origin else []
# Always allow local dev
if "http://localhost:5173" not in _cors_origins:
    _cors_origins.append("http://localhost:5173")
if "http://localhost:3000" not in _cors_origins:
    _cors_origins.append("http://localhost:3000")

app = FastAPI(
    title="FairLens API",
    version="1.0.0",
    description="AI fairness auditing for job application and loan approval models",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router,        prefix="/api/v1", tags=["health"])
app.include_router(upload.router,        prefix="/api/v1", tags=["upload"])
app.include_router(domain_config.router, prefix="/api/v1", tags=["domain-config"])
app.include_router(analyse.router,       prefix="/api/v1", tags=["analyse"])
app.include_router(mitigate.router,      prefix="/api/v1", tags=["mitigate"])
app.include_router(report.router,        prefix="/api/v1", tags=["report"])
app.include_router(chat.router,          prefix="/api/v1", tags=["chat"])
app.include_router(audits.router,        prefix="/api/v1", tags=["audits"])
app.include_router(cleanup.router,       prefix="/api/v1", tags=["cleanup"])


@app.get("/")
async def root():
    # In production the SPA catch-all below intercepts "/"; this runs in dev/API-only mode.
    if (_STATIC / "index.html").is_file():
        return FileResponse(str(_STATIC / "index.html"))
    return {"service": "FairLens API", "version": "1.0.0", "status": "running", "domains": ["job", "loan"]}


# ── Serve React SPA (production build only) ───────────────────────────────────
# Must be registered AFTER all API routers so /api/v1/* routes take priority.
if _STATIC.is_dir():
    if (_STATIC / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(_STATIC / "assets")), name="vite-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def _spa_fallback(full_path: str):
        candidate = (_STATIC / full_path).resolve()
        # Prevent path traversal outside static dir
        if candidate.is_relative_to(_STATIC_RESOLVED) and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_STATIC / "index.html"))
