"""
Unit tests for Pydantic schemas — no heavy dependencies.
"""
import pytest
from datetime import datetime, timezone
from pydantic import ValidationError

from app.models.schemas import (
    BiasMetrics,
    ShapExplanation,
    DomainType,
    AnalysisResult,
    UploadResponse,
    MitigationResult,
    ChatMessage,
    ChatRequest,
    HealthResponse,
)


class TestDomainType:
    def test_valid_values(self):
        assert DomainType("job") == DomainType.job
        assert DomainType("loan") == DomainType.loan

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            DomainType("other")

    def test_is_string(self):
        assert DomainType.job == "job"
        assert DomainType.loan == "loan"


class TestBiasMetrics:
    def test_required_fields(self):
        m = BiasMetrics(disparate_impact=0.75, statistical_parity_difference=-0.1)
        assert m.disparate_impact == 0.75
        assert m.statistical_parity_difference == -0.1
        assert m.equal_opportunity_difference is None
        assert m.average_odds_difference is None

    def test_all_fields(self):
        m = BiasMetrics(
            disparate_impact=0.82,
            statistical_parity_difference=0.05,
            equal_opportunity_difference=-0.12,
            average_odds_difference=None,
        )
        assert m.equal_opportunity_difference == -0.12

    def test_missing_required_raises(self):
        with pytest.raises(ValidationError):
            BiasMetrics(disparate_impact=0.75)  # missing spd


class TestShapExplanation:
    def test_basic(self):
        s = ShapExplanation(
            feature_importance={"age": 0.5, "sex": 0.3},
            top_biased_features=["age", "sex"],
        )
        assert s.feature_importance["age"] == 0.5
        assert s.top_biased_features[0] == "age"

    def test_empty_allowed(self):
        s = ShapExplanation(feature_importance={}, top_biased_features=[])
        assert s.feature_importance == {}


class TestAnalysisResult:
    def _make(self, **kwargs):
        defaults = dict(
            audit_id="abc-123",
            domain=DomainType.job,
            filename="model.pkl",
            bias_metrics=BiasMetrics(disparate_impact=0.75, statistical_parity_difference=-0.1),
            shap_explanation=ShapExplanation(feature_importance={"age": 0.5}, top_biased_features=["age"]),
            gemini_summary="Test summary.",
            risk_level="medium",
            timestamp=datetime.now(timezone.utc),
        )
        defaults.update(kwargs)
        return AnalysisResult(**defaults)

    def test_valid(self):
        r = self._make()
        assert r.audit_id == "abc-123"
        assert r.risk_level == "medium"

    def test_risk_level_validates(self):
        for valid in ("low", "medium", "high"):
            r = self._make(risk_level=valid)
            assert r.risk_level == valid

    def test_risk_level_invalid_raises(self):
        with pytest.raises(ValidationError):
            self._make(risk_level="critical")

    def test_model_dump_json_mode(self):
        r = self._make()
        d = r.model_dump(mode="json")
        assert isinstance(d["timestamp"], str)
        assert d["domain"] == "job"


class TestChatMessage:
    def test_user_role(self):
        m = ChatMessage(role="user", content="hello")
        assert m.role == "user"

    def test_invalid_role_raises(self):
        with pytest.raises(ValidationError):
            ChatMessage(role="system", content="hello")


class TestHealthResponse:
    def test_basic(self):
        h = HealthResponse(
            status="ok",
            timestamp=datetime.now(timezone.utc),
            service="FairLens",
        )
        assert h.status == "ok"
