"""
Unit tests for pure-Python helpers in bias_detector — no AIF360 required.
"""
import pytest

from app.models.schemas import BiasMetrics, DomainType
from app.services.bias_detector import compute_risk_level, DOMAIN_SPECS


class TestComputeRiskLevel:
    def _m(self, di):
        return BiasMetrics(disparate_impact=di, statistical_parity_difference=0.0)

    def test_low_at_08(self):
        assert compute_risk_level(self._m(0.8)) == "low"

    def test_low_above_08(self):
        assert compute_risk_level(self._m(1.0)) == "low"
        assert compute_risk_level(self._m(0.85)) == "low"

    def test_medium_at_06(self):
        assert compute_risk_level(self._m(0.6)) == "medium"

    def test_medium_between_06_08(self):
        assert compute_risk_level(self._m(0.7)) == "medium"
        assert compute_risk_level(self._m(0.79)) == "medium"

    def test_high_below_06(self):
        assert compute_risk_level(self._m(0.59)) == "high"
        assert compute_risk_level(self._m(0.3)) == "high"
        assert compute_risk_level(self._m(0.0)) == "high"

    def test_boundary_exactly_08_is_low(self):
        assert compute_risk_level(self._m(0.8)) == "low"

    def test_boundary_exactly_06_is_medium(self):
        assert compute_risk_level(self._m(0.6)) == "medium"


class TestDomainSpecs:
    def test_job_spec_exists(self):
        spec = DOMAIN_SPECS[DomainType.job]
        assert spec.label_col == "income"
        assert spec.protected_attr == "sex"
        assert spec.privileged_groups == [{"sex": 1}]
        assert spec.unprivileged_groups == [{"sex": 0}]
        assert spec.favorable_label == 1.0

    def test_loan_spec_exists(self):
        spec = DOMAIN_SPECS[DomainType.loan]
        assert spec.label_col == "credit"
        assert spec.protected_attr == "sex"
        assert spec.favorable_label == 1.0

    def test_both_domains_covered(self):
        assert DomainType.job in DOMAIN_SPECS
        assert DomainType.loan in DOMAIN_SPECS
