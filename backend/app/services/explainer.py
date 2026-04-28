"""
SHAP feature attribution explainer — framework-aware.

Strategy
--------
* Tree-based sklearn / XGBoost models  → shap.TreeExplainer   (exact, fast)
* Everything else (PyTorch, Keras, linear sklearn) → shap.KernelExplainer
  with a kmeans-summarised background dataset (model-agnostic, slower)

Output
------
ShapExplanation
  feature_importance : {feature_name: mean |SHAP| value}  — all features, sorted desc
  top_biased_features: top-5 feature names by mean |SHAP|
"""
from __future__ import annotations

import numpy as np
import shap

from app.models.schemas import ShapExplanation
from app.services.model_loader import LoadedModel, SKLEARN, XGBOOST, PYTORCH, KERAS

# sklearn tree families that TreeExplainer handles correctly
_SKLEARN_TREE_TYPES: tuple = ()
try:
    from sklearn.ensemble import (
        RandomForestClassifier,
        GradientBoostingClassifier,
        ExtraTreesClassifier,
        AdaBoostClassifier,
        HistGradientBoostingClassifier,
    )
    from sklearn.tree import DecisionTreeClassifier
    _SKLEARN_TREE_TYPES = (
        RandomForestClassifier,
        GradientBoostingClassifier,
        ExtraTreesClassifier,
        AdaBoostClassifier,
        HistGradientBoostingClassifier,
        DecisionTreeClassifier,
    )
except ImportError:
    pass

# Maximum rows used by KernelExplainer (keeps latency under control)
_KERNEL_SAMPLE_LIMIT = 50
_KERNEL_BACKGROUND_CLUSTERS = 10
_KERNEL_NSAMPLES = 100
# Maximum rows fed to TreeExplainer — large forests are slow; 300 gives stable importances
_TREE_SAMPLE_LIMIT = 300


def _is_tree_model(model: LoadedModel) -> bool:
    if model.framework == XGBOOST:
        return True
    if model.framework == SKLEARN and _SKLEARN_TREE_TYPES:
        return isinstance(model.model, _SKLEARN_TREE_TYPES)
    return False


def _shap_values_positive_class(raw) -> np.ndarray:
    """
    Normalise raw SHAP output to shape [n_samples, n_features] for the
    positive class regardless of explainer type or sklearn version.
    """
    # TreeExplainer on multi-output predict_proba → list of two arrays
    if isinstance(raw, list):
        return raw[1]
    # Some versions return ndarray of shape [n, f, 2]
    if isinstance(raw, np.ndarray) and raw.ndim == 3:
        return raw[:, :, 1]
    # KernelExplainer / already [n, f]
    return raw


# ── Public API ────────────────────────────────────────────────────────────────

def explain(
    model: LoadedModel,
    X: np.ndarray,
    feature_names: list[str],
    top_n: int = 5,
) -> ShapExplanation:
    """
    Compute SHAP feature importances for *model* on *X*.

    Parameters
    ----------
    model        : LoadedModel from model_loader.load_model().
    X            : Feature matrix, shape [n_samples, n_features].  Must NOT
                   include the label or protected attribute column.
    feature_names: Column names matching the columns of *X*.
    top_n        : Number of top features to list in top_biased_features.

    Returns
    -------
    ShapExplanation with feature_importance dict and top_biased_features list.
    """
    if len(feature_names) != X.shape[1]:
        raise ValueError(
            f"feature_names length ({len(feature_names)}) "
            f"does not match X columns ({X.shape[1]})."
        )

    if _is_tree_model(model):
        shap_vals = _tree_shap(model, X)
    else:
        shap_vals = _kernel_shap(model, X)

    shap_vals = _shap_values_positive_class(shap_vals)   # [n, f]

    mean_abs = np.abs(shap_vals).mean(axis=0)            # [f]
    mean_abs = np.nan_to_num(mean_abs, nan=0.0, posinf=0.0, neginf=0.0)

    sorted_idx = np.argsort(mean_abs)[::-1]
    feature_importance = {
        feature_names[i]: round(float(mean_abs[i]), 6)
        for i in sorted_idx
    }
    top_biased_features = [feature_names[i] for i in sorted_idx[:top_n]]

    return ShapExplanation(
        feature_importance=feature_importance,
        top_biased_features=top_biased_features,
    )


# ── Explainer backends ────────────────────────────────────────────────────────

def _tree_shap(model: LoadedModel, X: np.ndarray) -> np.ndarray:
    """TreeExplainer path — exact Shapley values, works for sklearn trees and XGBoost."""
    X_sample = X[:_TREE_SAMPLE_LIMIT]

    if model.framework == XGBOOST:
        import xgboost as xgb
        dmat = xgb.DMatrix(X_sample)
        explainer = shap.TreeExplainer(model.model)
        return explainer.shap_values(dmat)

    # sklearn tree
    explainer = shap.TreeExplainer(model.model)
    return explainer.shap_values(X_sample)


def _kernel_shap(model: LoadedModel, X: np.ndarray) -> np.ndarray:
    """
    KernelExplainer path — model-agnostic.
    Uses kmeans to summarise the background dataset for speed.
    predict_fn is wrapped to return only the positive-class probability
    (KernelExplainer expects a 1-D or [n,1] output).
    """
    X_sample = X[:_KERNEL_SAMPLE_LIMIT]

    # Background: kmeans summary of X_sample
    n_clusters = min(_KERNEL_BACKGROUND_CLUSTERS, len(X_sample))
    background = shap.kmeans(X_sample, n_clusters)

    # Wrap predict_fn to return P(positive) as a 1-D array
    def predict_positive(x: np.ndarray) -> np.ndarray:
        proba = model.predict_fn(x)
        if proba.ndim == 2:
            return proba[:, 1]
        return proba

    explainer = shap.KernelExplainer(predict_positive, background)
    return explainer.shap_values(X_sample, nsamples=_KERNEL_NSAMPLES, l1_reg="aic")
