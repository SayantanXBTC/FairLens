"""
Tests for gemini_service — only the fallback path (no API key needed).
"""
import pytest

from app.models.schemas import BiasMetrics, DomainType, ShapExplanation
from app.services.gemini_service import explain_bias, _human_ratio, _pass_fail, _fallback_summary


def _metrics(di=0.72, spd=-0.15, eod=-0.1, aod=None):
    return BiasMetrics(
        disparate_impact=di,
        statistical_parity_difference=spd,
        equal_opportunity_difference=eod,
        average_odds_difference=aod,
    )


def _shap():
    return ShapExplanation(
        feature_importance={"age": 0.5, "sex": 0.3, "education_num": 0.2},
        top_biased_features=["age", "sex", "education_num"],
    )


class TestHumanRatio:
    def test_perfect_parity(self):
        assert _human_ratio(1.0) == "10 women"

    def test_zero_returns_zero(self):
        result = _human_ratio(0.0)
        assert "0" in result

    def test_fractional(self):
        result = _human_ratio(0.75)
        assert "7.5" in result or "7" in result

    def test_none_returns_unknown(self):
        assert _human_ratio(None) == "unknown"


class TestPassFail:
    def test_passes_at_08(self):
        assert "PASSES" in _pass_fail(0.8)

    def test_fails_below_08(self):
        assert "FAILS" in _pass_fail(0.79)

    def test_none_returns_na(self):
        assert _pass_fail(None) == "N/A"


class TestFallbackSummary:
    def test_returns_string(self):
        result = _fallback_summary(DomainType.job, _metrics(), "high")
        assert isinstance(result, str)

    def test_has_four_sections(self):
        result = _fallback_summary(DomainType.job, _metrics(), "medium")
        for section in ("1.", "2.", "3.", "4."):
            assert section in result

    def test_job_domain_wording(self):
        result = _fallback_summary(DomainType.job, _metrics(), "high")
        assert "hiring" in result.lower() or "eeoc" in result.lower()

    def test_loan_domain_wording(self):
        result = _fallback_summary(DomainType.loan, _metrics(eod=None, aod=-0.1), "medium")
        assert "loan" in result.lower() or "ecoa" in result.lower()

    def test_risk_appears_in_output(self):
        for risk in ("low", "medium", "high"):
            result = _fallback_summary(DomainType.job, _metrics(), risk)
            assert risk.upper() in result


class TestExplainBiasNoKey:
    """explain_bias() with no GEMINI_API_KEY must return fallback string instantly."""

    def test_returns_string(self, monkeypatch):
        from app.core import config as cfg
        s = cfg.get_settings()
        monkeypatch.setattr(s, "gemini_api_key", "")
        result = explain_bias(DomainType.job, _metrics(), _shap(), "high")
        assert isinstance(result, str)
        assert len(result) > 50

    def test_fallback_contains_gemini_unavailable(self, monkeypatch):
        from app.core import config as cfg
        s = cfg.get_settings()
        monkeypatch.setattr(s, "gemini_api_key", "")
        result = explain_bias(DomainType.loan, _metrics(eod=None, aod=-0.1), _shap(), "medium")
        assert "GEMINI UNAVAILABLE" in result
