from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class DomainType(str, Enum):
    job = "job"
    loan = "loan"


# ── Column config (flexible user datasets) ───────────────────────────────────

class ColumnConfig(BaseModel):
    protected_col: str        # e.g. "gender", "sex", "Gender"
    label_col: str            # e.g. "hired", "approved", "income"
    privileged_value: int = 1   # numeric value that means male/privileged
    unprivileged_value: int = 0 # numeric value that means female/unprivileged


# ── Upload ────────────────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    file_id: str
    domain: DomainType
    filename: str
    message: str


# ── Bias metrics ──────────────────────────────────────────────────────────────

class BiasMetrics(BaseModel):
    disparate_impact: float
    statistical_parity_difference: float
    # job domain uses Equal Opportunity Difference
    equal_opportunity_difference: Optional[float] = None
    # loan domain uses Average Odds Difference
    average_odds_difference: Optional[float] = None


# ── Per-attribute bias result ─────────────────────────────────────────────────

class AttributeBiasResult(BaseModel):
    protected_attribute: str    # column name: "sex", "race", "age_group"
    attribute_label: str        # human label: "Gender", "Race/Ethnicity", "Age Group"
    privileged_label: str       # "Male", "White", "Older (≥40)"
    unprivileged_label: str     # "Female", "Non-white", "Younger (<40)"
    metrics: BiasMetrics
    risk_level: str = Field(..., pattern="^(low|medium|high)$")


# ── SHAP ──────────────────────────────────────────────────────────────────────

class ShapExplanation(BaseModel):
    feature_importance: Dict[str, float]   # feature → mean |SHAP| value
    top_biased_features: List[str]         # top 5 by absolute importance


# ── Full analysis result ──────────────────────────────────────────────────────

class AnalysisResult(BaseModel):
    audit_id: str
    domain: DomainType
    filename: str
    bias_metrics: BiasMetrics                            # primary (worst DI) attribute
    multi_attribute_results: List[AttributeBiasResult] = []  # all attributes tested
    shap_explanation: ShapExplanation
    gemini_summary: str
    risk_level: str = Field(..., pattern="^(low|medium|high)$")  # worst across all
    timestamp: datetime


# ── Mitigation ────────────────────────────────────────────────────────────────

class MitigationResult(BaseModel):
    audit_id: str
    domain: DomainType
    before: BiasMetrics
    after: BiasMetrics
    improvement_pct: float


# ── Chat ──────────────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str


class ChatRequest(BaseModel):
    audit_id: str
    domain: DomainType
    message: str
    history: List[ChatMessage] = []


class ChatResponse(BaseModel):
    reply: str
    history: List[ChatMessage]


# ── Domain config (returned by GET /api/v1/domain-config/{domain}) ────────────

class DomainConfig(BaseModel):
    domain: DomainType
    label_column: str
    protected_attribute: str
    privileged_group: str
    unprivileged_group: str
    regulation: str
    regulation_description: str
    metrics: List[str]
    demo_dataset: str
    expected_disparate_impact: float
    chart_color: str   # hex colour used in Recharts + PDF

    model_config = {"use_enum_values": True}


# ── Health ────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    timestamp: datetime
    service: str
