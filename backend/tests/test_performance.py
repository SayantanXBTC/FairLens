"""
Performance test: full pipeline (bias + SHAP + Gemini fallback) must finish in <30s.
No Firebase required — bypasses storage/Firestore, uses demo data + in-memory model.

Usage:
    python -m pytest tests/test_performance.py -v -s
"""
import pytest

# Skip entire module if the heavy ML stack (aif360, shap/numba) is unavailable.
# On dev machines with App Control the DLLs are blocked.
# In CI (Cloud Run, Python 3.9 venv) this module runs in full.
try:
    import aif360.metrics  # noqa: F401 — triggers matplotlib import chain
    import shap             # noqa: F401 — triggers numba import chain
except Exception as exc:
    pytest.skip(f"aif360/shap not fully available ({exc})", allow_module_level=True)

import time
import numpy as np

from app.models.schemas import DomainType
from app.utils.demo_data import load_demo_dataset
from app.services.bias_detector import detect_bias, compute_risk_level, DOMAIN_SPECS
from app.services.explainer import explain
from app.services.gemini_service import explain_bias
from app.services.model_loader import LoadedModel, SKLEARN

PERF_BUDGET_S = 30.0


def _train_rf(domain: DomainType):
    """Train a RandomForestClassifier on demo data — fast tree model."""
    from sklearn.ensemble import RandomForestClassifier

    df = load_demo_dataset(domain)
    spec = DOMAIN_SPECS[domain]
    feature_cols = [c for c in df.columns if c != spec.label_col]

    X = df[feature_cols].values
    y = df[spec.label_col].values

    clf = RandomForestClassifier(n_estimators=50, max_depth=6, random_state=42, n_jobs=-1)
    clf.fit(X, y)
    return clf, df, feature_cols


def _as_loaded_model(clf) -> LoadedModel:
    return LoadedModel(
        model=clf,
        framework=SKLEARN,
        predict_fn=lambda X: clf.predict_proba(X),
    )


# ── per-domain timing tests ───────────────────────────────────────────────────

@pytest.mark.parametrize("domain", [DomainType.job, DomainType.loan])
def test_pipeline_under_30s(domain: DomainType):
    """End-to-end pipeline must complete within PERF_BUDGET_S seconds."""
    clf, df, feature_cols = _train_rf(domain)
    model = _as_loaded_model(clf)
    spec = DOMAIN_SPECS[domain]
    X = df[feature_cols].values

    t0 = time.perf_counter()

    # Step 1: bias detection
    metrics = detect_bias(domain, df, model)
    t_bias = time.perf_counter()

    # Step 2: risk level
    risk = compute_risk_level(metrics)

    # Step 3: SHAP (TreeExplainer path for RF)
    shap_result = explain(model, X, feature_cols)
    t_shap = time.perf_counter()

    # Step 4: Gemini (no API key → instant fallback canned summary)
    gemini_summary = explain_bias(domain, metrics, shap_result, risk)
    t_end = time.perf_counter()

    elapsed_total = t_end - t0
    elapsed_bias  = t_bias - t0
    elapsed_shap  = t_shap - t_bias
    elapsed_llm   = t_end - t_shap

    print(
        f"\n[{domain.upper()}] "
        f"total={elapsed_total:.2f}s  "
        f"bias={elapsed_bias:.2f}s  "
        f"shap={elapsed_shap:.2f}s  "
        f"gemini={elapsed_llm:.2f}s"
    )

    # Assertions
    assert metrics.disparate_impact is not None, "DI must be computed"
    assert shap_result.feature_importance,        "SHAP must produce importances"
    assert isinstance(gemini_summary, str),       "Gemini must return a string"

    assert elapsed_total < PERF_BUDGET_S, (
        f"Pipeline for domain='{domain}' took {elapsed_total:.1f}s "
        f"— exceeds {PERF_BUDGET_S}s budget. "
        f"Breakdown: bias={elapsed_bias:.1f}s  shap={elapsed_shap:.1f}s  llm={elapsed_llm:.1f}s"
    )


@pytest.mark.parametrize("domain", [DomainType.job, DomainType.loan])
def test_bias_detection_under_5s(domain: DomainType):
    """AIF360 bias detection alone must be under 5s."""
    clf, df, feature_cols = _train_rf(domain)
    model = _as_loaded_model(clf)

    t0 = time.perf_counter()
    metrics = detect_bias(domain, df, model)
    elapsed = time.perf_counter() - t0

    print(f"\n[{domain.upper()}] bias_detection={elapsed:.2f}s  DI={metrics.disparate_impact}")
    assert elapsed < 5.0, f"bias detection took {elapsed:.1f}s — exceeds 5s budget"


@pytest.mark.parametrize("domain", [DomainType.job, DomainType.loan])
def test_shap_tree_under_10s(domain: DomainType):
    """TreeExplainer SHAP on RF must be under 10s for 1200-row dataset."""
    clf, df, feature_cols = _train_rf(domain)
    model = _as_loaded_model(clf)
    X = df[feature_cols].values

    t0 = time.perf_counter()
    shap_result = explain(model, X, feature_cols)
    elapsed = time.perf_counter() - t0

    print(f"\n[{domain.upper()}] shap_tree={elapsed:.2f}s  top={shap_result.top_biased_features[:3]}")
    assert elapsed < 10.0, f"TreeExplainer took {elapsed:.1f}s — exceeds 10s budget"
    assert len(shap_result.feature_importance) == len(feature_cols)


def test_demo_dataset_load_instant():
    """Demo CSV must load in <0.5s (fixture files should be pre-generated)."""
    for domain in [DomainType.job, DomainType.loan]:
        t0 = time.perf_counter()
        df = load_demo_dataset(domain)
        elapsed = time.perf_counter() - t0
        print(f"\n[{domain.upper()}] dataset_load={elapsed:.3f}s  rows={len(df)}")
        assert elapsed < 0.5, f"demo_data load took {elapsed:.2f}s"
        assert len(df) > 0
