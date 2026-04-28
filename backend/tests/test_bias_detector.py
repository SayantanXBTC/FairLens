"""
Integration tests for AIF360 bias detection.
Skipped automatically if aif360 is not importable (e.g. blocked DLL on this machine).
In CI (Cloud Run with Python 3.9 venv) these run in full.
"""
import pytest

try:
    import aif360.metrics  # noqa: F401 — triggers matplotlib; blocked by App Control on dev machine
except Exception as exc:
    pytest.skip(f"aif360 not fully available ({exc})", allow_module_level=True)

import numpy as np
from sklearn.ensemble import RandomForestClassifier

from app.models.schemas import DomainType
from app.services.bias_detector import detect_bias, compute_risk_level, DOMAIN_SPECS
from app.services.model_loader import LoadedModel, SKLEARN
from app.utils.demo_data import load_demo_dataset


def _train_rf(domain):
    df = load_demo_dataset(domain)
    spec = DOMAIN_SPECS[domain]
    feature_cols = [c for c in df.columns if c != spec.label_col]
    X = df[feature_cols].values
    y = df[spec.label_col].values
    clf = RandomForestClassifier(n_estimators=20, max_depth=4, random_state=0)
    clf.fit(X, y)
    return LoadedModel(model=clf, framework=SKLEARN, predict_fn=lambda X: clf.predict_proba(X)), df


@pytest.mark.parametrize("domain", [DomainType.job, DomainType.loan])
class TestDetectBias:
    def test_returns_bias_metrics(self, domain):
        model, df = _train_rf(domain)
        metrics = detect_bias(domain, df, model)
        assert metrics.disparate_impact is not None
        assert metrics.statistical_parity_difference is not None

    def test_di_in_valid_range(self, domain):
        model, df = _train_rf(domain)
        metrics = detect_bias(domain, df, model)
        assert 0.0 <= metrics.disparate_impact <= 5.0

    def test_job_has_eod_not_aod(self, domain):
        if domain != DomainType.job:
            pytest.skip("job-specific test")
        model, df = _train_rf(domain)
        metrics = detect_bias(domain, df, model)
        assert metrics.equal_opportunity_difference is not None
        assert metrics.average_odds_difference is None

    def test_loan_has_aod_not_eod(self, domain):
        if domain != DomainType.loan:
            pytest.skip("loan-specific test")
        model, df = _train_rf(domain)
        metrics = detect_bias(domain, df, model)
        assert metrics.average_odds_difference is not None
        assert metrics.equal_opportunity_difference is None

    def test_risk_level_valid_string(self, domain):
        model, df = _train_rf(domain)
        metrics = detect_bias(domain, df, model)
        risk = compute_risk_level(metrics)
        assert risk in ("low", "medium", "high")


@pytest.mark.parametrize("domain", [DomainType.job, DomainType.loan])
class TestDetectBiasErrors:
    def test_missing_label_col_raises(self, domain):
        import pandas as pd
        model, df = _train_rf(domain)
        spec = DOMAIN_SPECS[domain]
        bad_df = df.drop(columns=[spec.label_col])
        with pytest.raises(ValueError, match=spec.label_col):
            detect_bias(domain, bad_df, model)

    def test_missing_sex_col_raises(self, domain):
        import pandas as pd
        model, df = _train_rf(domain)
        bad_df = df.drop(columns=["sex"])
        with pytest.raises(ValueError, match="sex"):
            detect_bias(domain, bad_df, model)


def test_demo_data_has_meaningful_bias():
    """Demo datasets should produce DI < 1 (male favoured over female)."""
    for domain in [DomainType.job, DomainType.loan]:
        model, df = _train_rf(domain)
        metrics = detect_bias(domain, df, model)
        assert metrics.disparate_impact < 1.0, (
            f"Expected DI < 1 (male favoured) for {domain}, got {metrics.disparate_impact}"
        )
