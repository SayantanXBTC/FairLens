"""
Postprocessing bias mitigation via per-group threshold shifting.

Strategy
--------
The model's decision threshold for the *unprivileged* group (sex = 0, female) is
lowered below 0.5 so that more borderline cases receive a positive prediction.
We binary-search across thresholds [0.10 → 0.49] to find the value that brings
Disparate Impact closest to the regulatory target (0.80 by default).

This is a postprocessing technique — it requires only the trained model and a
dataset; no retraining is needed.

Public API
----------
run_mitigation(audit_id, target_di=0.80) → MitigationResult
"""
from __future__ import annotations

import io
import logging
from typing import Optional

import numpy as np
import pandas as pd

from aif360.metrics import BinaryLabelDatasetMetric, ClassificationMetric

from app.models.schemas import BiasMetrics, DomainType, MitigationResult
from app.services import firestore_service, storage_service
from app.services.bias_detector import DOMAIN_SPECS, DomainSpec, _make_bld
from app.services.model_loader import load_model_from_bytes
from app.utils.demo_data import load_demo_dataset

logger = logging.getLogger(__name__)

_THRESHOLD_STEPS = 80   # search granularity over [0.10, 0.49]


# ── Metric helper ─────────────────────────────────────────────────────────────

def _metrics_from_preds(
    domain: DomainType,
    dataset_df: pd.DataFrame,
    y_pred: np.ndarray,
    spec: DomainSpec,
) -> BiasMetrics:
    """Compute BiasMetrics given a binary prediction array (no model call)."""
    gnd_dataset = _make_bld(dataset_df, spec)

    pred_df = dataset_df.copy()
    pred_df[spec.label_col] = y_pred
    pred_dataset = _make_bld(pred_df, spec)

    ds_metric = BinaryLabelDatasetMetric(
        pred_dataset,
        privileged_groups=spec.privileged_groups,
        unprivileged_groups=spec.unprivileged_groups,
    )
    di  = float(ds_metric.disparate_impact())
    spd = float(ds_metric.statistical_parity_difference())

    cls = ClassificationMetric(
        gnd_dataset,
        pred_dataset,
        privileged_groups=spec.privileged_groups,
        unprivileged_groups=spec.unprivileged_groups,
    )

    eod: Optional[float] = None
    aod: Optional[float] = None
    if domain == DomainType.job:
        eod = float(cls.equal_opportunity_difference())
    else:
        aod = float(cls.average_odds_difference())

    return BiasMetrics(
        disparate_impact=round(di, 4),
        statistical_parity_difference=round(spd, 4),
        equal_opportunity_difference=round(eod, 4) if eod is not None else None,
        average_odds_difference=round(aod, 4) if aod is not None else None,
    )


# ── Core algorithm ────────────────────────────────────────────────────────────

def _threshold_search(
    scores: np.ndarray,
    is_unpriv: np.ndarray,
    domain: DomainType,
    dataset_df: pd.DataFrame,
    spec: DomainSpec,
    target_di: float,
) -> tuple[float, BiasMetrics]:
    """
    Search thresholds in [0.10, 0.49] applied only to the unprivileged group.
    Privileged group always uses threshold 0.50.

    Returns (best_threshold, best_BiasMetrics).
    """
    priv_preds = (scores >= 0.5).astype(float)

    best_thresh  = 0.5
    best_metrics = _metrics_from_preds(domain, dataset_df, priv_preds, spec)
    best_gap     = abs(best_metrics.disparate_impact - target_di)

    for step in range(_THRESHOLD_STEPS):
        # evenly spaced from 0.10 to 0.49 inclusive
        thresh = 0.10 + step * (0.39 / (_THRESHOLD_STEPS - 1))
        preds  = np.where(is_unpriv, (scores >= thresh).astype(float), priv_preds)
        m      = _metrics_from_preds(domain, dataset_df, preds, spec)
        gap    = abs(m.disparate_impact - target_di)
        if gap < best_gap:
            best_gap     = gap
            best_thresh  = thresh
            best_metrics = m

    return best_thresh, best_metrics


# ── Public API ────────────────────────────────────────────────────────────────

def run_mitigation(audit_id: str, target_di: float = 0.80) -> MitigationResult:
    """
    Apply postprocessing threshold mitigation for *audit_id*.

    Fetches the model and dataset from Firebase Storage (or demo fallback),
    computes before/after BiasMetrics, and saves the result to Firestore.

    Parameters
    ----------
    audit_id  : The audit whose model to mitigate.
    target_di : Target Disparate Impact (default 0.80 = EEOC 4/5ths rule).

    Returns
    -------
    MitigationResult with before/after BiasMetrics and improvement_pct.
    """
    # ── 1. Fetch audit record ─────────────────────────────────────────────────
    record = firestore_service.get_audit(audit_id)
    if record is None:
        raise RuntimeError(f"Audit '{audit_id}' not found.")
    if record["status"] != "completed":
        raise RuntimeError(
            f"Audit '{audit_id}' has status '{record['status']}' — "
            "mitigation requires a completed analysis."
        )

    domain   = DomainType(record["domain"])
    spec     = DOMAIN_SPECS[domain]
    filename = record["filename"]

    # ── 2. Load model ─────────────────────────────────────────────────────────
    logger.info(f"[{audit_id}] Downloading model for mitigation…")
    model_bytes = storage_service.download_bytes(record["model_storage_path"])
    model       = load_model_from_bytes(model_bytes, filename)

    # ── 3. Load dataset ───────────────────────────────────────────────────────
    dataset_path = record.get("dataset_storage_path")
    if dataset_path:
        csv_bytes  = storage_service.download_bytes(dataset_path)
        dataset_df = pd.read_csv(io.BytesIO(csv_bytes))
    else:
        dataset_df = load_demo_dataset(domain)

    # ── 4. Get model probability scores ──────────────────────────────────────
    feature_cols = [c for c in dataset_df.columns if c != spec.label_col]
    X      = dataset_df[feature_cols].values.astype(np.float64)
    proba  = model.predict_fn(X)
    scores = proba[:, 1] if proba.ndim == 2 else proba

    sex       = dataset_df[spec.protected_attr].values
    unpriv_val = spec.unprivileged_groups[0][spec.protected_attr]
    is_unpriv  = (sex == unpriv_val)

    # ── 5. Before: standard 0.5 threshold for all ────────────────────────────
    before_preds   = (scores >= 0.5).astype(float)
    before_metrics = _metrics_from_preds(domain, dataset_df, before_preds, spec)
    logger.info(f"[{audit_id}] Before mitigation: DI={before_metrics.disparate_impact:.4f}")

    # ── 6. Search for optimal unprivileged threshold ──────────────────────────
    best_thresh, after_metrics = _threshold_search(
        scores, is_unpriv, domain, dataset_df, spec, target_di
    )
    logger.info(
        f"[{audit_id}] After mitigation (thresh={best_thresh:.2f}): "
        f"DI={after_metrics.disparate_impact:.4f}"
    )

    # ── 7. Compute improvement ────────────────────────────────────────────────
    before_di = before_metrics.disparate_impact
    after_di  = after_metrics.disparate_impact
    if before_di > 0 and before_di < 1.0:
        # Fraction of the gap to target that was closed
        gap_before = abs(target_di - before_di)
        gap_after  = abs(target_di - after_di)
        improvement_pct = round(
            max(0.0, (gap_before - gap_after) / gap_before * 100), 2
        )
    else:
        improvement_pct = 0.0

    result = MitigationResult(
        audit_id=audit_id,
        domain=domain,
        before=before_metrics,
        after=after_metrics,
        improvement_pct=improvement_pct,
    )

    # ── 8. Persist to Firestore ───────────────────────────────────────────────
    firestore_service.save_mitigation(audit_id, result.model_dump(mode="json"))
    logger.info(f"[{audit_id}] Mitigation complete. Improvement: {improvement_pct:.1f}%")

    return result
