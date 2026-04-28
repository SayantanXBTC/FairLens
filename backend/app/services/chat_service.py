"""
Gemini-powered conversational Q&A grounded in a specific audit's results.

answer_question(audit_id, domain, message, history) → str

System context is injected via system_instruction so every turn has full access
to the audit metrics, SHAP features, risk level, and existing Gemini summary.
History is converted from our (user/assistant) schema to Gemini's (user/model).

Falls back to a canned response when GEMINI_API_KEY is absent (local dev).
"""
from __future__ import annotations

import logging
from typing import Optional

from app.core.config import get_settings
from app.models.schemas import ChatMessage, DomainType
from app.services import firestore_service

logger = logging.getLogger(__name__)

_MODEL_NAME = "gemini-2.5-flash"

_AUDIENCE = {
    DomainType.job:  "HR director or Chief People Officer",
    DomainType.loan: "Chief Risk Officer or lending compliance officer",
}
_REGULATION = {
    DomainType.job:  "EEOC / Title VII (4/5ths Disparate Impact rule)",
    DomainType.loan: "ECOA / Fair Housing Act",
}
_DOMAIN_LABEL = {
    DomainType.job:  "Job Application Reviewer",
    DomainType.loan: "Loan Approval Eligibility Checker",
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fv(v: Optional[float]) -> str:
    return 'N/A' if v is None else f'{v:.4f}'


def _fmt_multi_attr(multi_attr: list) -> str:
    if not multi_attr:
        return '  (no multi-attribute data)'
    lines = [f"  {'Attribute':<22} {'Privileged':<14} {'Unprivileged':<16} {'DI':>6}  {'Risk':<6}  Status"]
    lines.append('  ' + '─' * 74)
    for r in multi_attr:
        m       = r.get('metrics', {})
        di_val  = m.get('disparate_impact')
        risk_v  = r.get('risk_level', '?').upper()
        verdict = ('✓ PASS' if di_val and di_val >= 0.8 else '✗ FAIL') if di_val is not None else '?'
        lines.append(
            f"  {r.get('attribute_label','?'):<22}"
            f" {r.get('privileged_label','?'):<14}"
            f" {r.get('unprivileged_label','?'):<16}"
            f" {_fv(di_val):>6}  {risk_v:<6}  {verdict}"
        )
    return '\n'.join(lines)


def _build_system_prompt(record: dict, results: dict, domain: DomainType) -> str:
    metrics    = results.get('bias_metrics', {})
    shap_d     = results.get('shap_explanation', {})
    risk       = results.get('risk_level', 'unknown')
    gemini     = results.get('gemini_summary', '')
    multi_attr = results.get('multi_attribute_results', [])

    di  = metrics.get('disparate_impact')
    spd = metrics.get('statistical_parity_difference')
    eod = metrics.get('equal_opportunity_difference')
    aod = metrics.get('average_odds_difference')

    top_feats  = shap_d.get('top_biased_features', [])
    feat_lines = '\n'.join(f'  {i+1}. {f}' for i, f in enumerate(top_feats[:5])) or '  (no SHAP data)'

    domain_metric_line = ''
    if domain == DomainType.job and eod is not None:
        domain_metric_line = f'Equal Opportunity Difference : {_fv(eod)} (0 = equal true-positive rates across groups)'
    elif domain == DomainType.loan and aod is not None:
        domain_metric_line = f'Average Odds Difference      : {_fv(aod)} (0 = equal error rates across groups)'

    di_verdict    = ('≥ 0.80  ✓ PASSES' if di and di >= 0.8 else '< 0.80  ✗ FAILS') if di is not None else 'N/A'
    summary_block = f'\nEXISTING AI SUMMARY (excerpt)\n{"─"*30}\n{gemini[:600]}\n' if gemini else ''
    attr_table    = _fmt_multi_attr(multi_attr)

    # Primary attribute context
    primary    = multi_attr[0] if multi_attr else {}
    attr_label = primary.get('attribute_label', 'Protected Attribute')

    return f"""You are a machine learning fairness compliance expert advising a {_AUDIENCE[domain]}.
You have full access to the results of a FairLens bias audit described below.

AUDIT CONTEXT
─────────────
Domain     : {_DOMAIN_LABEL[domain]}
Regulation : {_REGULATION[domain]}
Risk Level : {risk.upper()}
Model file : {record.get('filename', 'unknown')}
Audit ID   : {record.get('audit_id', '')}

ALL PROTECTED ATTRIBUTES TESTED
────────────────────────────────
{attr_table}

PRIMARY CONCERN ({attr_label.upper()}) — WORST DISPARATE IMPACT
────────────────────────────────────────────────────────────────
Disparate Impact (DI)           : {_fv(di)}  ({di_verdict} 4/5ths rule)
Statistical Parity Difference   : {_fv(spd)}  (0 = no selection-rate gap between groups)
{domain_metric_line}

TOP SHAP BIAS DRIVERS (mean |SHAP|)
────────────────────────────────────
{feat_lines}
{summary_block}
RESPONSE RULES
──────────────
- Maximum 4 sentences. Plain English — no formulas unless explicitly asked.
- Always relate your answer to the specific numbers above.
- When discussing bias, mention which protected attribute(s) are affected.
- Name features or metrics by their exact labels when relevant.
- Be direct about compliance risk and next steps.
- Address the user as their trusted compliance advisor."""


def _to_gemini_history(history: list[ChatMessage]) -> list:
    """Convert user/assistant schema → google.genai Content format."""
    from google.genai import types
    return [
        types.Content(
            role="model" if m.role == "assistant" else "user",
            parts=[types.Part(text=m.content)],
        )
        for m in history
    ]


# ── Public API ────────────────────────────────────────────────────────────────

def answer_question(
    audit_id: str,
    domain: DomainType,
    message: str,
    history: list[ChatMessage],
) -> str:
    """
    Ask Gemini a question grounded in the audit's bias results.

    Fetches the Firestore record for context, builds a system prompt with
    bias metrics and SHAP features, sends the message with history, and
    returns the plain-text reply.

    Falls back to a canned message if GEMINI_API_KEY is not configured.
    """
    api_key = get_settings().gemini_api_key
    if not api_key:
        logger.warning("GEMINI_API_KEY not set — chat fallback active.")
        return (
            "[Gemini API not configured — local dev fallback]\n\n"
            "Set GEMINI_API_KEY in backend/.env to enable conversational Q&A. "
            "In the meantime, the full AI analysis is in the 'AI Explanation' panel above."
        )

    record = firestore_service.get_audit(audit_id)
    if record is None:
        return f"Could not retrieve audit '{audit_id}' from Firestore."

    results = record.get('results') or {}
    system_prompt = _build_system_prompt(record, results, domain)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        chat = client.chats.create(
            model=_MODEL_NAME,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.3,
                max_output_tokens=600,
            ),
            history=_to_gemini_history(history),
        )
        response = chat.send_message(message)
        return response.text.strip()

    except Exception as exc:
        exc_name = type(exc).__name__
        logger.error(f"Gemini chat failed for {audit_id}: {exc}", exc_info=True)
        if "ResourceExhausted" in exc_name or "429" in str(exc):
            return (
                "The AI assistant is temporarily rate-limited (free tier quota). "
                "Please wait 30 seconds and try again — your question will be answered."
            )
        return "Unable to generate a response right now. Please try again in a moment."
