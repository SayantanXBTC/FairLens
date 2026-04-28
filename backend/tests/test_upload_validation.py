"""
Tests for upload endpoint validation helpers — extension + size checks.
fastapi is a lightweight dep, should be present in CI venv.
"""
import pytest

try:
    from app.api.upload import _validate_extension, _validate_size
    from fastapi import HTTPException
except (ImportError, ModuleNotFoundError) as exc:
    pytest.skip(f"Firebase/Google Cloud packages not available locally ({exc})", allow_module_level=True)


class TestValidateExtension:
    def test_pkl_allowed(self):
        _validate_extension("model.pkl")  # no exception

    def test_h5_allowed(self):
        _validate_extension("model.h5")

    def test_pt_allowed(self):
        _validate_extension("model.pt")

    def test_pth_allowed(self):
        _validate_extension("weights.pth")

    def test_json_allowed(self):
        _validate_extension("model.json")

    def test_ubj_allowed(self):
        _validate_extension("model.ubj")

    def test_uppercase_extension_allowed(self):
        # extension normalised to lower
        _validate_extension("model.PKL")

    def test_exe_rejected(self):
        with pytest.raises(HTTPException) as exc:
            _validate_extension("malware.exe")
        assert exc.value.status_code == 422

    def test_py_rejected(self):
        with pytest.raises(HTTPException) as exc:
            _validate_extension("evil.py")
        assert exc.value.status_code == 422

    def test_no_extension_rejected(self):
        with pytest.raises(HTTPException):
            _validate_extension("no_extension")

    def test_error_message_mentions_extension(self):
        with pytest.raises(HTTPException) as exc:
            _validate_extension("file.sh")
        assert ".sh" in exc.value.detail


class TestValidateSize:
    def test_small_file_allowed(self):
        _validate_size(b"x" * 1024, "tiny.pkl")  # 1 KB

    def test_max_boundary_allowed(self):
        from app.core.config import get_settings
        max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
        _validate_size(b"x" * (max_bytes - 1), "borderline.pkl")

    def test_over_limit_rejected(self):
        from app.core.config import get_settings
        max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
        with pytest.raises(HTTPException) as exc:
            _validate_size(b"x" * (max_bytes + 1), "toobig.pkl")
        assert exc.value.status_code == 413

    def test_error_mentions_filename(self):
        from app.core.config import get_settings
        max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
        with pytest.raises(HTTPException) as exc:
            _validate_size(b"x" * (max_bytes + 1), "mymodel.pkl")
        assert "mymodel.pkl" in exc.value.detail
