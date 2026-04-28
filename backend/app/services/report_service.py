"""
PDF audit report generation — FPDF2 + matplotlib.

generate_pdf(record, results) → bytes
  record  : Firestore audit document dict
  results : AnalysisResult dict (from record['results'])

Layout (A4 portrait)
  1. Branded header bar (domain color)
  2. Audit metadata
  3. Risk level banner
  4. Bias metrics table (DI / SPD / EOD or AOD)
  5. DI semicircle gauge (matplotlib)
  6. SHAP feature importance chart (matplotlib)
  7. Gemini AI explanation text
  8. Footer with audit ID
"""
from __future__ import annotations

import io
from typing import Optional

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from fpdf import FPDF

from app.models.schemas import DomainType

_DOMAIN_RGB: dict[DomainType, tuple] = {
    DomainType.job:  (79, 70, 229),   # #4F46E5 indigo
    DomainType.loan: (5, 150, 105),   # #059669 emerald
}
_DOMAIN_LABEL = {
    DomainType.job:  'Job Application Reviewer',
    DomainType.loan: 'Loan Approval Eligibility Checker',
}
_REGULATION = {
    DomainType.job:  'EEOC / Title VII of the Civil Rights Act',
    DomainType.loan: 'ECOA / Fair Housing Act',
}


# ── Color helpers ─────────────────────────────────────────────────────────────

def _risk_rgb(risk: str) -> tuple:
    return {'low': (16, 185, 129), 'medium': (245, 158, 11), 'high': (239, 68, 68)}.get(
        risk, (100, 116, 139)
    )


def _di_rgb(v: Optional[float]) -> tuple:
    if v is None:   return (100, 116, 139)
    if v >= 0.8:    return (16, 185, 129)
    if v >= 0.6:    return (245, 158, 11)
    return (239, 68, 68)


def _spd_rgb(v: Optional[float]) -> tuple:
    if v is None:      return (100, 116, 139)
    a = abs(v)
    if a <= 0.05:      return (16, 185, 129)
    if a <= 0.10:      return (245, 158, 11)
    return (239, 68, 68)


def _hex(rgb: tuple) -> str:
    return '#{:02x}{:02x}{:02x}'.format(*rgb)


def _safe(text: str) -> str:
    """Encode to Latin-1 (FPDF core fonts only support Latin-1)."""
    return text.encode('latin-1', errors='replace').decode('latin-1')


def _fv(v: Optional[float]) -> str:
    return 'N/A' if v is None else f'{v:.4f}'


# ── Chart helpers ─────────────────────────────────────────────────────────────

def _gauge_png(di: Optional[float]) -> bytes:
    """Semicircle arc gauge for Disparate Impact."""
    fig, ax = plt.subplots(figsize=(4.5, 2.8), facecolor='#0F0F1A')
    ax.set_facecolor('#0F0F1A')
    ax.axis('off')

    theta_full = np.linspace(np.pi, 0, 300)
    cx_full    = np.cos(theta_full)
    cy_full    = np.sin(theta_full)

    # Background track
    line, = ax.plot(cx_full, cy_full, color='#1E293B', lw=20)
    line.set_solid_capstyle('round')

    # Value arc
    di_v = max(0.0, min(1.0, di if di is not None else 0.0))
    arc_hex = '#10B981' if di_v >= 0.8 else ('#F59E0B' if di_v >= 0.6 else '#EF4444')
    theta_v = np.linspace(np.pi, np.pi - di_v * np.pi, 300)
    vline, = ax.plot(np.cos(theta_v), np.sin(theta_v), color=arc_hex, lw=20)
    vline.set_solid_capstyle('round')

    # 0.8 threshold tick (angle 36° from positive-x)
    a08 = 0.2 * np.pi
    ax.plot(
        [0.80 * np.cos(a08), 1.16 * np.cos(a08)],
        [0.80 * np.sin(a08), 1.16 * np.sin(a08)],
        color='#475569', lw=2,
    )
    ax.text(1.32 * np.cos(a08), 1.32 * np.sin(a08), '0.8',
            color='#64748B', fontsize=9, ha='center', va='center')

    # Center text
    val_str = f'{di:.3f}' if di is not None else 'N/A'
    ax.text(0, 0.22, val_str, color='white', fontsize=28, ha='center', va='center', fontweight='bold')
    ax.text(0, -0.06, 'DISPARATE IMPACT', color='#475569', fontsize=7.5,
            ha='center', va='center', fontfamily='monospace')

    # Range labels
    ax.text(-1.32, -0.10, '0', color='#475569', fontsize=9, ha='center')
    ax.text(0,      1.25, '0.5', color='#475569', fontsize=9, ha='center')
    ax.text(1.32,  -0.10, '1',   color='#475569', fontsize=9, ha='center')

    ax.set_xlim(-1.6, 1.6)
    ax.set_ylim(-0.28, 1.50)
    ax.set_aspect('equal')

    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                facecolor='#0F0F1A', edgecolor='none')
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def _shap_png(feature_importance: dict, color_rgb: tuple, top_n: int = 8) -> bytes:
    """Horizontal bar chart for SHAP feature importance."""
    pairs = sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)[:top_n]
    if not pairs:
        return b''

    names = [p[0] for p in pairs][::-1]
    vals  = [p[1] for p in pairs][::-1]
    hex_c = _hex(color_rgb)
    max_v = max(vals) if vals else 1.0

    fig, ax = plt.subplots(figsize=(6.5, max(2.5, len(names) * 0.5)), facecolor='#0F0F1A')
    ax.set_facecolor('#0F0F1A')

    bars = ax.barh(names, vals, color=hex_c, alpha=0.85, height=0.55)

    ax.set_xlabel('Mean |SHAP| value', color='#64748B', fontsize=9)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(axis='both', length=0)
    ax.xaxis.set_tick_params(labelcolor='#475569', labelsize=8)
    ax.yaxis.set_tick_params(labelcolor='#64748B', labelsize=9)
    ax.xaxis.label.set_color('#64748B')
    ax.grid(axis='x', color='#1E293B', linewidth=0.6)

    for bar, val in zip(bars, vals):
        ax.text(
            bar.get_width() + max_v * 0.02,
            bar.get_y() + bar.get_height() / 2,
            f'{val:.4f}',
            va='center', ha='left', color='#64748B', fontsize=8,
        )

    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                facecolor='#0F0F1A', edgecolor='none')
    plt.close(fig)
    buf.seek(0)
    return buf.read()


# ── Public API ────────────────────────────────────────────────────────────────

def generate_pdf(record: dict, results: dict) -> bytes:
    """
    Build a domain-branded PDF audit report.

    Parameters
    ----------
    record  : Firestore audit document
    results : AnalysisResult payload (from record['results'])

    Returns
    -------
    Raw PDF bytes.
    """
    domain    = DomainType(record.get('domain', 'job'))
    d_rgb     = _DOMAIN_RGB[domain]
    d_label   = _DOMAIN_LABEL[domain]
    regulation = _REGULATION[domain]
    audit_id  = record.get('audit_id', '')
    filename  = record.get('filename', '')

    metrics = results.get('bias_metrics', {})
    shap_d  = results.get('shap_explanation', {})
    risk    = results.get('risk_level', 'medium')
    gemini  = results.get('gemini_summary', '')

    di  = metrics.get('disparate_impact')
    spd = metrics.get('statistical_parity_difference')
    eod = metrics.get('equal_opportunity_difference')
    aod = metrics.get('average_odds_difference')

    gauge_bytes = _gauge_png(di)
    feat_map    = shap_d.get('feature_importance', {})
    shap_bytes  = _shap_png(feat_map, d_rgb) if feat_map else b''

    # ── PDF setup ─────────────────────────────────────────────────────────────
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_margins(15, 15, 15)
    W = pdf.w - 30  # usable width

    # ── 1. Header bar ─────────────────────────────────────────────────────────
    pdf.set_fill_color(*d_rgb)
    pdf.rect(0, 0, pdf.w, 30, style='F')
    pdf.set_text_color(255, 255, 255)
    pdf.set_font('Helvetica', 'B', 16)
    pdf.set_xy(15, 7)
    pdf.cell(0, 8, 'FairLens  |  Bias Audit Report', ln=True)
    pdf.set_font('Helvetica', '', 9)
    pdf.set_xy(15, 18)
    pdf.cell(0, 6, _safe(f'{d_label}  \xb7  {regulation}'))

    # ── 2. Audit metadata ─────────────────────────────────────────────────────
    pdf.set_xy(15, 34)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(W / 2, 5, _safe(f'Audit ID: {audit_id}'))
    pdf.cell(W / 2, 5, _safe(f'Model: {filename}'), ln=True)
    pdf.ln(2)

    # ── 3. Risk banner ────────────────────────────────────────────────────────
    r_rgb = _risk_rgb(risk)
    pdf.set_fill_color(*r_rgb)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font('Helvetica', 'B', 10)
    pdf.cell(W, 10, f'  {risk.upper()} RISK', fill=True, ln=True)
    pdf.ln(5)

    # ── 4. Bias metrics table ─────────────────────────────────────────────────
    pdf.set_text_color(30, 41, 59)
    pdf.set_font('Helvetica', 'B', 10)
    pdf.cell(W, 6, 'Bias Metrics', ln=True)
    pdf.ln(1)

    col = [W * 0.50, W * 0.16, W * 0.34]
    pdf.set_font('Helvetica', 'B', 8)
    pdf.set_text_color(71, 85, 105)
    for txt, w in zip(['Metric', 'Value', 'Guidance'], col):
        pdf.cell(w, 5, txt, border='B')
    pdf.ln()

    rows = [
        ('Disparate Impact (DI)', _fv(di),  _di_rgb(di),  '>= 0.80 passes EEOC 4/5ths rule'),
        ('Statistical Parity Difference', _fv(spd), _spd_rgb(spd), 'Closer to 0 = better'),
    ]
    if domain == DomainType.job:
        rows.append(('Equal Opportunity Difference', _fv(eod), _spd_rgb(eod), 'Closer to 0 = better'))
    else:
        rows.append(('Average Odds Difference', _fv(aod), _spd_rgb(aod), 'Closer to 0 = better'))

    for label, val, vrgb, note in rows:
        pdf.set_font('Helvetica', '', 8)
        pdf.set_text_color(30, 41, 59)
        pdf.cell(col[0], 7, label)
        pdf.set_font('Helvetica', 'B', 9)
        pdf.set_text_color(*vrgb)
        pdf.cell(col[1], 7, val)
        pdf.set_font('Helvetica', '', 7)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(col[2], 7, note, ln=True)

    pdf.ln(5)

    # ── 5. DI gauge ───────────────────────────────────────────────────────────
    pdf.set_font('Helvetica', 'B', 10)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(W, 6, 'Disparate Impact Gauge', ln=True)
    pdf.ln(1)
    pdf.image(io.BytesIO(gauge_bytes), x=15 + W / 4, w=W / 2)
    pdf.ln(3)

    # ── 6. SHAP chart ─────────────────────────────────────────────────────────
    if shap_bytes:
        pdf.set_font('Helvetica', 'B', 10)
        pdf.set_text_color(30, 41, 59)
        pdf.cell(W, 6, 'Feature Importance (SHAP)', ln=True)
        pdf.set_font('Helvetica', '', 7)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(W, 4, 'Mean |SHAP| value - higher = greater influence on bias outcome', ln=True)
        pdf.ln(1)
        pdf.image(io.BytesIO(shap_bytes), x=15, w=W)
        pdf.ln(3)

    # ── 7. Gemini summary ─────────────────────────────────────────────────────
    if gemini:
        pdf.set_font('Helvetica', 'B', 10)
        pdf.set_text_color(30, 41, 59)
        pdf.cell(W, 6, 'AI Explanation (Gemini)', ln=True)
        pdf.ln(1)
        pdf.set_font('Helvetica', '', 8)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(W, 5, _safe(gemini))

    # ── 8. Footer ─────────────────────────────────────────────────────────────
    pdf.set_y(-15)
    pdf.set_font('Helvetica', '', 7)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 5, _safe(f'Generated by FairLens  \xb7  Audit ID: {audit_id}'), align='C')

    return bytes(pdf.output())
