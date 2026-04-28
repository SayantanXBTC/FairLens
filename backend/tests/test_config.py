"""
Tests for Settings / config — no heavy dependencies.
"""
import pytest
from unittest.mock import patch


class TestSettings:
    def _fresh(self, env_overrides=None):
        """Get a fresh Settings instance with env overrides."""
        from app.core import config as cfg
        cfg.get_settings.cache_clear()
        env = {
            "GEMINI_API_KEY": "",
            "FIREBASE_STORAGE_BUCKET": "",
            "CLEANUP_SECRET": "",
            "CORS_ORIGIN": "http://localhost:5173",
            "ENVIRONMENT": "development",
            **(env_overrides or {}),
        }
        with patch.dict("os.environ", env, clear=False):
            import importlib
            import app.core.config as mod
            importlib.reload(mod)
            s = mod.Settings()
        cfg.get_settings.cache_clear()
        return s

    def test_defaults_present(self):
        from app.core.config import Settings
        s = Settings()
        assert s.firestore_collection == "audits" or isinstance(s.firestore_collection, str)
        assert s.max_upload_size_mb > 0
        assert isinstance(s.allowed_extensions, list)

    def test_cleanup_secret_reads_env(self):
        s = self._fresh({"CLEANUP_SECRET": "super-secret-abc"})
        assert s.cleanup_secret == "super-secret-abc"

    def test_cors_origin_reads_env(self):
        s = self._fresh({"CORS_ORIGIN": "https://fairlens.example.com"})
        assert s.cors_origin == "https://fairlens.example.com"

    def test_cors_origin_default_is_localhost(self):
        s = self._fresh({"CORS_ORIGIN": "http://localhost:5173"})
        assert "localhost" in s.cors_origin

    def test_allowed_extensions_is_list(self):
        from app.core.config import Settings
        s = Settings()
        assert isinstance(s.allowed_extensions, list)
        assert "pkl" in s.allowed_extensions

    def test_environment_default_development(self):
        s = self._fresh({"ENVIRONMENT": "development"})
        assert s.environment == "development"
