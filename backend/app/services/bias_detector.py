"""
AIF360 bias detector — multi-attribute, domain-aware.

detect_all_biases() checks every recognised protected attribute present in the
dataset (sex/gender, race/ethnicity, age, disability, marital_status) and
returns per-attribute results sorted worst-first (lowest DI first).

detect_bias() is a backward-compatible wrapper that returns BiasMetrics for
the primary protected attribute only.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd
from aif360.datasets import BinaryLabelDataset
from aif360.metrics import BinaryLabelDatasetMetric, ClassificationMetric

from app.models.schemas import AttributeBiasResult, BiasMetrics, DomainType
from app.services.model_loader import LoadedModel

logger = logging.getLogger(__name__)


# ── Domain configuration ──────────────────────────────────────────────────────

@dataclass(frozen=True)
class DomainSpec:
    label_col: str
    protected_attr: str
    privileged_groups: list
    unprivileged_groups: list
    favorable_label: float
    unfavorable_label: float


DOMAIN_SPECS: dict[str, DomainSpec] = {
    DomainType.job: DomainSpec(
        label_col="income",
        protected_attr="sex",
        privileged_groups=[{"sex": 1}],
        unprivileged_groups=[{"sex": 0}],
        favorable_label=1.0,
        unfavorable_label=0.0,
    ),
    DomainType.loan: DomainSpec(
        label_col="credit",
        protected_attr="sex",
        privileged_groups=[{"sex": 1}],
        unprivileged_groups=[{"sex": 0}],
        favorable_label=1.0,
        unfavorable_label=0.0,
    ),
}


# ── Protected attribute registry ──────────────────────────────────────────────

@dataclass(frozen=True)
class ProtectedAttrSpec:
    attribute: str
    attribute_label: str
    privileged_label: str
    unprivileged_label: str
    privileged_value: int = 1
    unprivileged_value: int = 0
    continuous_threshold: Optional[float] = None  # binarise continuous col at this value


KNOWN_PROTECTED_ATTRS: dict[str, ProtectedAttrSpec] = {
    "sex":            ProtectedAttrSpec("sex",            "Gender",           "Male",        "Female"),
    "gender":         ProtectedAttrSpec("gender",         "Gender",           "Male",        "Female"),
    "race":           ProtectedAttrSpec("race",           "Race/Ethnicity",   "White",       "Non-white"),
    "ethnicity":      ProtectedAttrSpec("ethnicity",      "Race/Ethnicity",   "White",       "Non-white"),
    "age":            ProtectedAttrSpec("age",            "Age Group",        "Older (≥40)", "Younger (<40)", continuous_threshold=40.0),
    "age_group":      ProtectedAttrSpec("age_group",      "Age Group",        "Older",       "Younger"),
    "disability":     ProtectedAttrSpec("disability",     "Disability",       "Non-disabled","Disabled",  privileged_value=0, unprivileged_value=1),
    "marital_status": ProtectedAttrSpec("marital_status", "Marital Status",   "Married",     "Unmarried"),
    "nationality":    ProtectedAttrSpec("nationality",    "Nationality",      "Domestic",    "Foreign"),
}


# ── Internal helpers ──────────────────────────────────────────────────────────

def _sf(v: float, lo: float = -10.0, hi: float = 10.0) -> float:
    """Clamp inf/nan to finite JSON-safe values."""
    if math.isnan(v):
        return 0.0
    if math.isinf(v):
        return hi if v > 0 else lo
    return round(v, 4)


def _make_bld(df: pd.DataFrame, label_col: str, protected_col: str) -> BinaryLabelDataset:
    return BinaryLabelDataset(
        df=df.copy(),
        label_names=[label_col],
        protected_attribute_names=[protected_col],
        favorable_label=1.0,
        unfavorable_label=0.0,
    )


def _predict_labels(model: LoadedModel, X: np.ndarray, threshold: float = 0.5) -> np.ndarray:
    proba = model.predict_fn(X)
    if proba.ndim == 2:
        return (proba[:, 1] >= threshold).astype(float)
    return (proba >= threshold).astype(float)


def _compute_metrics(
    domain: DomainType,
    gnd_df: pd.DataFrame,
    pred_df: pd.DataFrame,
    label_col: str,
    protected_col: str,
    privileged_value: int,
    unprivileged_value: int,
) -> BiasMetrics:
    priv   = [{protected_col: privileged_value}]
    unpriv = [{protected_col: unprivileged_value}]

    gnd_ds  = _make_bld(gnd_df,  label_col, protected_col)
    pred_ds = _make_bld(pred_df, label_col, protected_col)

    dm  = BinaryLabelDatasetMetric(pred_ds, privileged_groups=priv, unprivileged_groups=unpriv)
    di  = _sf(float(dm.disparate_impact()), lo=0.0, hi=9.9999)
    spd = _sf(float(dm.statistical_parity_difference()))

    cm  = ClassificationMetric(gnd_ds, pred_ds, privileged_groups=priv, unprivileged_groups=unpriv)
    eod: Optional[float] = None
    aod: Optional[float] = None
    if domain == DomainType.job:
        eod = _sf(float(cm.equal_opportunity_difference()))
    else:
        aod = _sf(float(cm.average_odds_difference()))

    return BiasMetrics(
        disparate_impact=di,
        statistical_parity_difference=spd,
        equal_opportunity_difference=eod,
        average_odds_difference=aod,
    )


def _check_attribute(
    domain: DomainType,
    gnd_df: pd.DataFrame,
    pred_df: pd.DataFrame,
    label_col: str,
    col_name: str,
    spec: ProtectedAttrSpec,
) -> Optional[AttributeBiasResult]:
    """Run AIF360 for one attribute. Returns None if column absent or group values missing."""
    if col_name not in gnd_df.columns:
        return None
    col_vals = set(gnd_df[col_name].dropna().unique())
    if spec.privileged_value not in col_vals or spec.unprivileged_value not in col_vals:
        logger.debug("Skipping '%s': missing privileged/unprivileged group values.", col_name)
        return None
    try:
        metrics = _compute_metrics(
            domain, gnd_df, pred_df, label_col, col_name,
            spec.privileged_value, spec.unprivileged_value,
        )
        return AttributeBiasResult(
            protected_attribute=col_name,
            attribute_label=spec.attribute_label,
            privileged_label=spec.privileged_label,
            unprivileged_label=spec.unprivileged_label,
            metrics=metrics,
            risk_level=compute_risk_level(metrics),
        )
    except Exception as exc:
        logger.warning("Bias check failed for '%s': %s", col_name, exc)
        return None


# ── Public API ────────────────────────────────────────────────────────────────

def detect_all_biases(
    domain: DomainType,
    dataset_df: pd.DataFrame,
    model: LoadedModel,
    primary_protected_col: Optional[str] = None,
    label_col: Optional[str] = None,
    privileged_value: int = 1,
    unprivileged_value: int = 0,
) -> list[AttributeBiasResult]:
    """
    Detect bias across all recognised protected attributes found in the dataset.

    Always evaluates the primary_protected_col (or domain default).
    Auto-detects any additional columns whose names match KNOWN_PROTECTED_ATTRS.
    Continuous 'age' columns are binarised at the configured threshold.

    Returns list sorted ascending by DI (most biased / lowest DI first).
    """
    eff_label = label_col or DOMAIN_SPECS[domain].label_col
    if eff_label not in dataset_df.columns:
        raise ValueError(f"Dataset must contain label column '{eff_label}'.")

    # Predictions are computed once and reused across all attribute checks.
    feature_cols = [c for c in dataset_df.columns if c != eff_label]
    X = dataset_df[feature_cols].values.astype(np.float64)
    y_pred = _predict_labels(model, X)

    pred_base = dataset_df.copy()
    pred_base[eff_label] = y_pred

    results: list[AttributeBiasResult] = []
    checked: set[str] = set()

    def _try(df: pd.DataFrame, pred_df: pd.DataFrame, col: str, spec: ProtectedAttrSpec) -> None:
        if col in checked:
            return
        checked.add(col)
        r = _check_attribute(domain, df, pred_df, eff_label, col, spec)
        if r:
            results.append(r)

    # 1. Primary protected attribute
    eff_primary = primary_protected_col or DOMAIN_SPECS[domain].protected_attr
    if eff_primary in dataset_df.columns:
        spec = KNOWN_PROTECTED_ATTRS.get(eff_primary.lower()) or ProtectedAttrSpec(
            attribute=eff_primary,
            attribute_label=eff_primary.replace("_", " ").title(),
            privileged_label=f"Group {privileged_value}",
            unprivileged_label=f"Group {unprivileged_value}",
            privileged_value=privileged_value,
            unprivileged_value=unprivileged_value,
        )
        _try(dataset_df, pred_base, eff_primary, spec)

    # 2. Auto-detect other known protected attributes
    for col in dataset_df.columns:
        col_lower = col.lower()
        if col_lower not in KNOWN_PROTECTED_ATTRS:
            continue
        spec = KNOWN_PROTECTED_ATTRS[col_lower]

        if spec.continuous_threshold is not None and dataset_df[col].nunique() > 5:
            # Binarise continuous column (e.g. age → age_group)
            threshold = spec.continuous_threshold
            derived = f"{col}_group"
            df_aug   = dataset_df.copy()
            pred_aug = pred_base.copy()
            df_aug[derived]   = (dataset_df[col] >= threshold).astype(int)
            pred_aug[derived] = df_aug[derived]
            age_spec = KNOWN_PROTECTED_ATTRS.get("age_group") or ProtectedAttrSpec(
                attribute=derived,
                attribute_label=spec.attribute_label,
                privileged_label=spec.privileged_label,
                unprivileged_label=spec.unprivileged_label,
            )
            _try(df_aug, pred_aug, derived, age_spec)
            checked.add(col)
            continue

        _try(dataset_df, pred_base, col, spec)

    results.sort(key=lambda r: r.metrics.disparate_impact)
    return results


def detect_bias(
    domain: DomainType,
    dataset_df: pd.DataFrame,
    model: LoadedModel,
    threshold: float = 0.5,
    protected_col: Optional[str] = None,
    label_col: Optional[str] = None,
    privileged_value: int = 1,
    unprivileged_value: int = 0,
) -> BiasMetrics:
    """Backward-compatible single-attribute wrapper. Returns metrics for the primary attribute."""
    eff_label     = label_col     or DOMAIN_SPECS[domain].label_col
    eff_protected = protected_col or DOMAIN_SPECS[domain].protected_attr

    if eff_label not in dataset_df.columns:
        raise ValueError(f"Dataset must contain label column '{eff_label}'.")
    if eff_protected not in dataset_df.columns:
        raise ValueError(f"Dataset must contain protected attribute column '{eff_protected}'.")

    results = detect_all_biases(
        domain, dataset_df, model,
        primary_protected_col=protected_col,
        label_col=label_col,
        privileged_value=privileged_value,
        unprivileged_value=unprivileged_value,
    )
    if not results:
        raise ValueError(f"Could not compute bias metrics for '{eff_protected}'.")
    # Return worst (first after sort) — primary attribute result is always included
    primary_col = eff_protected if eff_protected in dataset_df.columns else (results[0].protected_attribute)
    primary = next((r for r in results if r.protected_attribute == primary_col), results[0])
    return primary.metrics


def compute_risk_level(metrics: BiasMetrics) -> str:
    """
    DI >= 0.8  → low    (within EEOC acceptable range)
    0.6 ≤ DI < 0.8 → medium
    DI < 0.6   → high
    """
    di = metrics.disparate_impact
    if di >= 0.8:
        return "low"
    elif di >= 0.6:
        return "medium"
    return "high"


def bias_metrics_to_dict(metrics: BiasMetrics) -> dict:
    return {k: v for k, v in metrics.model_dump().items() if v is not None}
