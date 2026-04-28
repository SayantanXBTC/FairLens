"""
Tests for SHAP explainer — tree and kernel paths.
Skipped if shap or sklearn not available.
"""
import pytest

try:
    import shap    # noqa: F401
    import sklearn  # noqa: F401
except Exception as exc:
    pytest.skip(f"shap/sklearn not fully available ({exc})", allow_module_level=True)

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from app.models.schemas import DomainType
from app.services.explainer import explain
from app.services.model_loader import LoadedModel, SKLEARN
from app.utils.demo_data import load_demo_dataset
from app.services.bias_detector import DOMAIN_SPECS


def _rf_model(domain):
    df = load_demo_dataset(domain)
    spec = DOMAIN_SPECS[domain]
    feature_cols = [c for c in df.columns if c != spec.label_col]
    X = df[feature_cols].values
    y = df[spec.label_col].values
    clf = RandomForestClassifier(n_estimators=10, max_depth=3, random_state=0)
    clf.fit(X, y)
    return LoadedModel(model=clf, framework=SKLEARN, predict_fn=lambda X: clf.predict_proba(X)), X, feature_cols


def _lr_model(domain):
    df = load_demo_dataset(domain)
    spec = DOMAIN_SPECS[domain]
    feature_cols = [c for c in df.columns if c != spec.label_col]
    X = df[feature_cols].values
    y = df[spec.label_col].values
    clf = LogisticRegression(max_iter=200, random_state=0)
    clf.fit(X, y)
    return LoadedModel(model=clf, framework=SKLEARN, predict_fn=lambda X: clf.predict_proba(X)), X, feature_cols


@pytest.mark.parametrize("domain", [DomainType.job, DomainType.loan])
class TestTreeExplainer:
    def test_returns_shap_explanation(self, domain):
        model, X, cols = _rf_model(domain)
        result = explain(model, X, cols)
        assert result.feature_importance
        assert result.top_biased_features

    def test_feature_count_matches(self, domain):
        model, X, cols = _rf_model(domain)
        result = explain(model, X, cols)
        assert len(result.feature_importance) == len(cols)

    def test_top_features_subset_of_all(self, domain):
        model, X, cols = _rf_model(domain)
        result = explain(model, X, cols)
        for feat in result.top_biased_features:
            assert feat in result.feature_importance

    def test_top_5_max(self, domain):
        model, X, cols = _rf_model(domain)
        result = explain(model, X, cols)
        assert len(result.top_biased_features) <= 5

    def test_importances_are_positive(self, domain):
        model, X, cols = _rf_model(domain)
        result = explain(model, X, cols)
        for v in result.feature_importance.values():
            assert v >= 0.0

    def test_top_feature_has_highest_importance(self, domain):
        model, X, cols = _rf_model(domain)
        result = explain(model, X, cols)
        if len(result.top_biased_features) < 2:
            pytest.skip("Need at least 2 features")
        top = result.top_biased_features[0]
        second = result.top_biased_features[1]
        assert result.feature_importance[top] >= result.feature_importance[second]


class TestExplainerErrors:
    def test_mismatched_feature_names_raises(self):
        model, X, cols = _rf_model(DomainType.job)
        with pytest.raises(ValueError, match="feature_names length"):
            explain(model, X, cols[:-1])  # one fewer name than columns


class TestKernelExplainer:
    """LogisticRegression triggers the KernelExplainer path."""

    def test_kernel_path_returns_result(self):
        model, X, cols = _lr_model(DomainType.job)
        result = explain(model, X, cols)
        assert result.feature_importance
        assert len(result.feature_importance) == len(cols)
