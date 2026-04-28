"""
Gemini 2.5 Flash plain-English bias explanations — multi-attribute aware.

Two domain prompt templates:
  job  → EEOC / Title VII framing, audience = HR director
  loan → ECOA / Fair Housing Act framing, audience = Chief Risk Officer

Includes all tested protected attributes (gender, race, age, etc.) in context.
Falls back to a canned summary if GEMINI_API_KEY is missing (local dev).
"""
from __future__ import annotations

import logging
from typing import Optional

from app.core.config import get_settings
from app.models.schemas import BiasMetrics, DomainType, ShapExplanation

logger = logging.getLogger(__name__)

_MODEL_NAME = "gemini-2.5-flash"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _human_ratio(di: Optional[float], unprivileged_label: str = "women") -> str:
    if di is None:
        return "unknown"
    n = round(di * 10, 1)
    count_str = f"~{n}" if n != int(n) else str(int(n))
    return f"{count_str} {unprivileged_label.lower()}"


def _fmt_features(shap: ShapExplanation) -> str:
    lines = []
    for i, feat in enumerate(shap.top_biased_features, 1):
        score = shap.feature_importance.get(feat, 0.0)
        lines.append(f"  {i}. {feat}  (mean |SHAP| = {score:.4f})")
    return "\n".join(lines) if lines else "  (no SHAP data available)"


def _pass_fail(di: Optional[float]) -> str:
    if di is None:
        return "N/A"
    return "✓ PASSES 4/5ths rule" if di >= 0.8 else "✗ FAILS 4/5ths rule"


def _fmt_attribute_table(multi_results: list) -> str:
    """Format all per-attribute results as an aligned summary table."""
    if not multi_results:
        return "  (no multi-attribute data)"
    lines = [f"  {'Attribute':<22} {'Privileged':<14} {'Unprivileged':<16} {'DI':>6}  {'Risk':<6}  Status"]
    lines.append("  " + "─" * 76)
    for r in multi_results:
        verdict = "✓ PASS" if r.metrics.disparate_impact >= 0.8 else "✗ FAIL"
        lines.append(
            f"  {r.attribute_label:<22} {r.privileged_label:<14} {r.unprivileged_label:<16}"
            f" {r.metrics.disparate_impact:>6.4f}  {r.risk_level.upper():<6}  {verdict}"
        )
    return "\n".join(lines)


# ── Prompt builders ───────────────────────────────────────────────────────────

def _job_prompt(metrics: BiasMetrics, shap: ShapExplanation, risk: str,
                multi_results: list | None = None) -> str:
    di  = metrics.disparate_impact
    spd = metrics.statistical_parity_difference
    eod = metrics.equal_opportunity_difference

    primary = multi_results[0] if multi_results else None
    priv_label   = primary.privileged_label   if primary else "Privileged Group"
    unpriv_label = primary.unprivileged_label if primary else "Unprivileged Group"
    attr_label   = primary.attribute_label    if primary else "Protected Attribute"

    top_feature   = shap.top_biased_features[0] if shap.top_biased_features else "unknown"
    features_text = _fmt_features(shap)
    attr_table    = _fmt_attribute_table(multi_results or [])
    ratio         = _human_ratio(di, unpriv_label)

    return f"""You are a workplace fairness compliance expert writing a concise briefing for an HR director.

A job application AI model was audited for bias across protected attributes. Summarise the findings in plain English — no formulas, no jargon.

─── AUDIT CONTEXT ───────────────────────────────────────────
Domain     : Job Application Reviewer
Regulation : Title VII of the Civil Rights Act / EEOC Uniform Guidelines
Key rule   : Disparate Impact (DI) must be ≥ 0.80 (EEOC 4/5ths rule)
             to avoid a presumption of adverse impact.

─── ALL PROTECTED ATTRIBUTES TESTED ────────────────────────
{attr_table}

─── PRIMARY CONCERN ({attr_label.upper()}) ──────────────────
Disparate Impact (DI)               : {di:.4f}  {_pass_fail(di)}
Statistical Parity Difference (SPD) : {spd:.4f}  (0 = perfect parity)
Equal Opportunity Difference (EOD)  : {eod:.4f}  (0 = equal true-positive rates)
Overall Risk Level                  : {risk.upper()}

Plain-English translation of DI:
  For every 10 {priv_label.lower()} who receive a positive hiring decision,
  the model awards the same outcome to only {ratio} on average.

─── SHAP — TOP BIAS DRIVERS ─────────────────────────────────
{features_text}
  The single strongest driver of disparity is "{top_feature}".

─── INSTRUCTIONS ────────────────────────────────────────────
Write your response using EXACTLY these four labelled sections.
Keep each section brief and direct.

1. WHAT THIS MEANS
   2–3 sentences. Name the most biased attribute. Use the "for every 10 {priv_label.lower()}, X {unpriv_label.lower()}" framing.
   Explain what this means for actual hiring decisions.

2. LEGAL COMPLIANCE
   1–2 sentences. Which attributes fail EEOC guidelines? State yes or no for each and the reason.

3. BUSINESS RISK
   1–2 sentences. Describe the most concrete risks (EEOC investigation, class-action lawsuit, media exposure).
   Mention if multiple protected groups are affected.

4. TOP RECOMMENDATION
   One action sentence. Name the feature "{top_feature}" specifically.
   What is the single most impactful step the HR director should take first?

Write for a senior non-technical executive. Be direct and specific."""


def _loan_prompt(metrics: BiasMetrics, shap: ShapExplanation, risk: str,
                 multi_results: list | None = None) -> str:
    di  = metrics.disparate_impact
    spd = metrics.statistical_parity_difference
    aod = metrics.average_odds_difference

    primary = multi_results[0] if multi_results else None
    priv_label   = primary.privileged_label   if primary else "Privileged Group"
    unpriv_label = primary.unprivileged_label if primary else "Unprivileged Group"
    attr_label   = primary.attribute_label    if primary else "Protected Attribute"

    top_feature   = shap.top_biased_features[0] if shap.top_biased_features else "unknown"
    features_text = _fmt_features(shap)
    attr_table    = _fmt_attribute_table(multi_results or [])
    ratio         = _human_ratio(di, unpriv_label)

    return f"""You are a consumer lending compliance expert writing a concise briefing for a Chief Risk Officer.

A loan approval AI model was audited for bias across protected attributes. Summarise the findings in plain English — no formulas, no jargon.

─── AUDIT CONTEXT ───────────────────────────────────────────
Domain     : Loan Approval Eligibility Checker
Regulation : Equal Credit Opportunity Act (ECOA) / Fair Housing Act
Key rule   : Disparate Impact (DI) must be ≥ 0.80.
             Average Odds Difference (AOD) near 0 indicates fairness
             in both approval and denial rates across groups.

─── ALL PROTECTED ATTRIBUTES TESTED ────────────────────────
{attr_table}

─── PRIMARY CONCERN ({attr_label.upper()}) ──────────────────
Disparate Impact (DI)               : {di:.4f}  {_pass_fail(di)}
Statistical Parity Difference (SPD) : {spd:.4f}  (0 = perfect parity)
Average Odds Difference (AOD)       : {aod:.4f}  (0 = equal error rates)
Overall Risk Level                  : {risk.upper()}

Plain-English translation of DI:
  For every 10 {priv_label.lower()} approved for a loan,
  the model approves only {ratio} on average.

─── SHAP — TOP BIAS DRIVERS ─────────────────────────────────
{features_text}
  The single strongest driver of disparity is "{top_feature}".

─── INSTRUCTIONS ────────────────────────────────────────────
Write your response using EXACTLY these four labelled sections.
Keep each section brief and direct.

1. WHAT THIS MEANS
   2–3 sentences. Name the most biased attribute. Use the "for every 10 {priv_label.lower()}, X {unpriv_label.lower()}" framing.
   Explain what this means for actual lending decisions.

2. LEGAL COMPLIANCE
   1–2 sentences. Which attributes fail ECOA / Fair Housing Act? State yes or no for each and the reason.

3. REGULATORY RISK
   1–2 sentences. Describe the most concrete risks (CFPB enforcement, class-action lawsuit, licence revocation).
   Mention if multiple protected groups are affected.

4. TOP RECOMMENDATION
   One action sentence. Name the feature "{top_feature}" specifically.
   What is the single most impactful step the CRO should take first?

Write for a senior non-technical executive. Be direct and specific."""


# ── Fallback for local dev ────────────────────────────────────────────────────

def _fallback_summary(domain: DomainType, metrics: BiasMetrics, risk: str,
                      multi_results: list | None = None) -> str:
    di         = metrics.disparate_impact
    compliant  = di >= 0.8
    regulation = "EEOC 4/5ths rule" if domain == DomainType.job else "ECOA threshold"
    context    = "hiring" if domain == DomainType.job else "loan approval"
    audience   = "Business" if domain == DomainType.job else "Regulatory"

    primary = multi_results[0] if multi_results else None
    priv_label   = primary.privileged_label   if primary else "privileged group"
    unpriv_label = primary.unprivileged_label if primary else "unprivileged group"
    attr_label   = primary.attribute_label    if primary else "protected attribute"

    ratio = _human_ratio(di, unpriv_label)

    failing = [r for r in (multi_results or []) if r.metrics.disparate_impact < 0.8]
    failing_str = ", ".join(r.attribute_label for r in failing) if failing else "none"

    risk_body = (
        "Low risk for now — continue monitoring quarterly."
        if compliant else
        f"High risk — deployment without mitigation may expose the organisation to regulatory action across: {failing_str}."
    )

    return (
        f"[GEMINI UNAVAILABLE — local dev fallback]\n\n"
        f"1. WHAT THIS MEANS\n"
        f"The model's worst Disparate Impact is {di:.4f} ({attr_label}). "
        f"For every 10 {priv_label.lower()} who receive a positive {context} decision, "
        f"approximately {ratio} receive the same outcome. "
        f"Overall risk is rated {risk.upper()}.\n\n"
        f"2. LEGAL COMPLIANCE\n"
        f"{'Likely compliant' if compliant else 'Likely NON-COMPLIANT'} with the {regulation} "
        f"(threshold: DI ≥ 0.80). Attributes failing: {failing_str}.\n\n"
        f"3. {audience.upper()} RISK\n"
        f"{risk_body}\n\n"
        f"4. TOP RECOMMENDATION\n"
        f"Apply postprocessing threshold calibration (see /api/v1/mitigate) to bring Disparate Impact "
        f"toward 0.80 before re-evaluating deployment readiness."
    )


# ── Public API ────────────────────────────────────────────────────────────────

def explain_bias(
    domain: DomainType,
    metrics: BiasMetrics,
    shap: ShapExplanation,
    risk: str,
    multi_attribute_results: list | None = None,
) -> str:
    """
    Call Gemini and return a plain-English bias explanation covering all tested
    protected attributes. Falls back to a canned summary when GEMINI_API_KEY is
    not set.
    """
    api_key = get_settings().gemini_api_key
    if not api_key:
        logger.warning("GEMINI_API_KEY not set — using fallback summary.")
        return _fallback_summary(domain, metrics, risk, multi_attribute_results)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        if domain == DomainType.job:
            prompt = _job_prompt(metrics, shap, risk, multi_attribute_results)
        else:
            prompt = _loan_prompt(metrics, shap, risk, multi_attribute_results)

        response = client.models.generate_content(
            model=_MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.25,
                max_output_tokens=1500,
            ),
        )
        return response.text.strip()

    except Exception as exc:
        logger.error(f"Gemini call failed: {exc}")
        return _fallback_summary(domain, metrics, risk, multi_attribute_results)
