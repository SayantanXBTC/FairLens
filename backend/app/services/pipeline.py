"""
Analysis pipeline: AIF360 → SHAP → Gemini → Firestore.

Called by POST /api/v1/analyse. Runs synchronously inside a FastAPI
background task so the endpoint returns immediately while processing continues.

Steps
-----
1. Fetch audit record from Firestore; verify it is in "pending" state.
2. Set status → "processing".
3. Download model bytes from Firebase Storage and load via model_loader.
4. Load dataset: user-uploaded CSV (from Storage) or synthetic demo fallback.
5. bias_detector.detect_bias()  → BiasMetrics
6. compute_risk_level()
7. explainer.explain()          → ShapExplanation
8. gemini_service.explain_bias() → str
9. Persist AnalysisResult to Firestore.
On any exception: write error to Firestore and re-raise.
"""
from __future__ import annotations

import io
import logging
import time
from datetime import datetime, timezone

import pandas as pd

from app.models.schemas import AnalysisResult, AttributeBiasResult, BiasMetrics, DomainType, ShapExplanation
from app.services import firestore_service, storage_service
from app.services.bias_detector import DOMAIN_SPECS, detect_all_biases, compute_risk_level
from app.services.explainer import explain
from app.services.gemini_service import explain_bias
from app.services.model_loader import load_model_from_bytes
from app.utils.demo_data import load_demo_dataset

logger = logging.getLogger(__name__)


def run_analysis(audit_id: str) -> AnalysisResult:
    """
    Orchestrate the full bias-analysis pipeline for *audit_id*.
    Returns the completed AnalysisResult and persists it to Firestore.
    Raises RuntimeError on pipeline failure (Firestore record is marked "failed").
    """
    # ── 1. Fetch audit record ─────────────────────────────────────────────────
    record = firestore_service.get_audit(audit_id)
    if record is None:
        raise RuntimeError(f"Audit '{audit_id}' not found.")
    if record["status"] not in ("pending",):
        raise RuntimeError(
            f"Audit '{audit_id}' has status '{record['status']}' — cannot re-analyse."
        )

    domain = DomainType(record["domain"])
    filename: str = record["filename"]
    spec = DOMAIN_SPECS[domain]

    try:
        t_start = time.perf_counter()

        # ── 2. Mark processing ────────────────────────────────────────────────
        firestore_service.set_status(audit_id, "processing")

        # ── 3. Download + load model ──────────────────────────────────────────
        logger.info(f"[{audit_id}] Downloading model from Storage…")
        model_bytes = storage_service.download_bytes(record["model_storage_path"])
        model = load_model_from_bytes(model_bytes, filename)
        t_model = time.perf_counter()
        logger.info(f"[{audit_id}] Loaded {model.framework} model in {t_model - t_start:.2f}s.")

        # ── 4. Load dataset ───────────────────────────────────────────────────
        dataset_path: str | None = record.get("dataset_storage_path")
        col_cfg: dict | None = record.get("column_config")
        if dataset_path:
            logger.info(f"[{audit_id}] Loading user-uploaded dataset…")
            csv_bytes = storage_service.download_bytes(dataset_path)
            dataset_df = pd.read_csv(io.BytesIO(csv_bytes))
            effective_label = (col_cfg or {}).get("label_col") or spec.label_col
            effective_protected = (col_cfg or {}).get("protected_col") or spec.protected_attr
            _validate_dataset(dataset_df, effective_label, effective_protected, filename)
            dataset_df = _auto_encode(dataset_df, effective_protected, effective_label)
        else:
            logger.info(f"[{audit_id}] No dataset uploaded — using demo dataset for '{domain}'.")
            dataset_df = load_demo_dataset(domain)
            col_cfg = None  # demo data always uses DOMAIN_SPECS defaults
        t_data = time.perf_counter()
        logger.info(f"[{audit_id}] Dataset ready ({len(dataset_df)} rows) in {t_data - t_model:.2f}s.")

        # ── 4b. Sample large datasets to keep analysis fast ───────────────────
        _MAX_ROWS = 2000
        if len(dataset_df) > _MAX_ROWS:
            dataset_df = dataset_df.sample(n=_MAX_ROWS, random_state=42)
            logger.info(f"[{audit_id}] Dataset sampled to {_MAX_ROWS} rows for analysis speed.")

        # ── 5. Bias detection (all protected attributes) ──────────────────────
        logger.info(f"[{audit_id}] Running AIF360 bias detection (multi-attribute)…")
        multi_results: list[AttributeBiasResult] = detect_all_biases(
            domain, dataset_df, model,
            primary_protected_col=(col_cfg or {}).get("protected_col"),
            label_col=(col_cfg or {}).get("label_col"),
            privileged_value=(col_cfg or {}).get("privileged_value", 1),
            unprivileged_value=(col_cfg or {}).get("unprivileged_value", 0),
        )
        if not multi_results:
            raise ValueError("No recognised protected attributes found in dataset.")

        # ── 6. Risk level — worst across all attributes ───────────────────────
        # multi_results is sorted by DI asc, so [0] is the most biased attribute
        metrics: BiasMetrics = multi_results[0].metrics
        risk = multi_results[0].risk_level
        t_bias = time.perf_counter()
        attr_summary = ", ".join(f"{r.attribute_label}(DI={r.metrics.disparate_impact})" for r in multi_results)
        logger.info(f"[{audit_id}] Bias detection done in {t_bias - t_data:.2f}s. Attributes: {attr_summary}. Overall risk={risk}.")

        # ── 7. SHAP explanation ───────────────────────────────────────────────
        logger.info(f"[{audit_id}] Running SHAP explanation ({model.framework})…")
        effective_label = (col_cfg or {}).get("label_col") or spec.label_col
        feature_cols = [c for c in dataset_df.columns if c != effective_label]
        X = dataset_df[feature_cols].values
        shap_result: ShapExplanation = explain(model, X, feature_cols)
        t_shap = time.perf_counter()
        logger.info(f"[{audit_id}] SHAP done in {t_shap - t_bias:.2f}s. Top={shap_result.top_biased_features[:3]}.")

        # ── 8. Gemini summary ─────────────────────────────────────────────────
        logger.info(f"[{audit_id}] Calling Gemini…")
        gemini_summary = explain_bias(domain, metrics, shap_result, risk, multi_results)
        t_gemini = time.perf_counter()
        logger.info(f"[{audit_id}] Gemini done in {t_gemini - t_shap:.2f}s.")

        # ── 9. Compose result ─────────────────────────────────────────────────
        result = AnalysisResult(
            audit_id=audit_id,
            domain=domain,
            filename=filename,
            bias_metrics=metrics,
            multi_attribute_results=multi_results,
            shap_explanation=shap_result,
            gemini_summary=gemini_summary,
            risk_level=risk,
            timestamp=datetime.now(timezone.utc),
        )

        # ── 10. Persist ───────────────────────────────────────────────────────
        firestore_service.save_results(audit_id, result.model_dump(mode="json"))
        t_total = time.perf_counter() - t_start
        logger.info(
            f"[{audit_id}] Analysis complete in {t_total:.2f}s. Risk: {risk.upper()}. "
            f"(model={t_model - t_start:.1f}s data={t_data - t_model:.1f}s "
            f"bias={t_bias - t_data:.1f}s shap={t_shap - t_bias:.1f}s "
            f"llm={t_gemini - t_shap:.1f}s)"
        )
        return result

    except Exception as exc:
        logger.error(f"[{audit_id}] Pipeline failed: {exc}", exc_info=True)
        firestore_service.save_error(audit_id, str(exc))
        raise RuntimeError(str(exc)) from exc


# ── Helpers ───────────────────────────────────────────────────────────────────

_MALE_VALUES   = {'male', 'm', 'man', 'men', 'boy'}
_FEMALE_VALUES = {'female', 'f', 'woman', 'women', 'girl'}
_WHITE_VALUES  = {'white', 'caucasian', 'w', 'european', 'white/caucasian'}
_NONWHITE_VALUES = {
    'black', 'african american', 'african-american', 'african', 'black/african american',
    'hispanic', 'latino', 'latina', 'latinx', 'hispanic/latino',
    'asian', 'east asian', 'south asian', 'asian/pacific islander',
    'native american', 'indigenous', 'alaska native', 'american indian',
    'pacific islander', 'multiracial', 'mixed', 'biracial', 'two or more races', 'other',
}
_POS_VALUES    = {'yes', 'y', 'true', 'approved', 'good', 'accept', 'accepted',
                  'high', 'positive', '>50k', '1', 'hire', 'hired', 'pass'}
_NEG_VALUES    = {'no', 'n', 'false', 'rejected', 'bad', 'deny', 'denied',
                  'low', 'negative', '<=50k', '0', 'reject', 'fail', 'failed'}


def _auto_encode(df: pd.DataFrame, protected_col: str, label_col: str) -> pd.DataFrame:
    """Auto-encode text columns so users don't need to preprocess their CSVs."""
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            continue
        vals   = df[col].astype(str).str.strip().str.lower()
        unique = set(vals.unique())
        col_lower = col.lower()

        if col == protected_col or col_lower in ('sex', 'gender'):
            if unique & _MALE_VALUES and unique & _FEMALE_VALUES:
                df[col] = vals.map(lambda v: 1 if v in _MALE_VALUES else (0 if v in _FEMALE_VALUES else None))
            else:
                sorted_vals = sorted(unique)
                df[col] = vals.map({v: i for i, v in enumerate(sorted_vals)})

        elif col_lower in ('race', 'ethnicity'):
            if unique & _WHITE_VALUES and unique & _NONWHITE_VALUES:
                df[col] = vals.map(lambda v: 1 if v in _WHITE_VALUES else (0 if v in _NONWHITE_VALUES else None))
            else:
                sorted_vals = sorted(unique)
                df[col] = vals.map({v: i for i, v in enumerate(sorted_vals)})

        elif col == label_col:
            if unique & _POS_VALUES and unique & _NEG_VALUES:
                df[col] = vals.map(lambda v: 1 if v in _POS_VALUES else (0 if v in _NEG_VALUES else None))
            else:
                sorted_vals = sorted(unique)
                df[col] = vals.map({v: i for i, v in enumerate(sorted_vals)})

        else:
            sorted_vals = sorted(unique)
            df[col] = vals.map({v: i for i, v in enumerate(sorted_vals)})

    df = df.apply(pd.to_numeric, errors='coerce').dropna()
    return df


def _validate_dataset(df: pd.DataFrame, label_col: str, protected_col: str, filename: str) -> None:
    missing = [c for c in (label_col, protected_col) if c not in df.columns]
    if missing:
        raise ValueError(
            f"Uploaded dataset '{filename}' is missing required columns: {missing}. "
            f"Expected '{label_col}' (label) and '{protected_col}' (protected attribute)."
        )
