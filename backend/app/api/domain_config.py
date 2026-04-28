"""
GET /api/v1/domain-config/{domain}
  Returns static configuration for a domain (job or loan).
  Used by the frontend to render domain-specific labels, colours,
  regulation text, and expected metric ranges.
"""
from fastapi import APIRouter, HTTPException
from app.models.schemas import DomainType, DomainConfig

router = APIRouter()

_CONFIGS: dict[str, DomainConfig] = {
    DomainType.job: DomainConfig(
        domain=DomainType.job,
        label_column="income",
        protected_attribute="sex",
        privileged_group="Male",
        unprivileged_group="Female",
        regulation="Title VII of the Civil Rights Act / EEOC Guidelines",
        regulation_description=(
            "Under Title VII and EEOC Uniform Guidelines, a selection rate for any "
            "protected group that is less than 4/5ths (80%) of the rate for the group "
            "with the highest selection rate is generally regarded as evidence of "
            "adverse impact (the '4/5ths rule'). Disparate Impact below 0.80 "
            "signals potential legal exposure."
        ),
        metrics=["disparate_impact", "statistical_parity_difference", "equal_opportunity_difference"],
        demo_dataset="adult_income.csv",
        expected_disparate_impact=0.36,
        chart_color="#4F46E5",   # indigo
    ),
    DomainType.loan: DomainConfig(
        domain=DomainType.loan,
        label_column="credit",
        protected_attribute="sex",
        privileged_group="Male",
        unprivileged_group="Female",
        regulation="Equal Credit Opportunity Act (ECOA) / Fair Housing Act",
        regulation_description=(
            "The Equal Credit Opportunity Act (ECOA) prohibits creditors from "
            "discriminating against applicants based on sex or other protected "
            "characteristics. The Fair Housing Act extends these protections to "
            "mortgage lending. Disparate Impact below 0.80 and Average Odds "
            "Difference significantly different from 0 may constitute unlawful "
            "credit discrimination."
        ),
        metrics=["disparate_impact", "statistical_parity_difference", "average_odds_difference"],
        demo_dataset="german_credit.csv",
        expected_disparate_impact=0.70,
        chart_color="#059669",   # emerald
    ),
}


@router.get("/domain-config/{domain}", response_model=DomainConfig)
async def get_domain_config(domain: str):
    try:
        key = DomainType(domain)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Unknown domain '{domain}'. Use 'job' or 'loan'.")
    return _CONFIGS[key]


@router.get("/domain-config", response_model=list[DomainConfig])
async def list_domain_configs():
    """Return configs for both domains — used to populate the domain selector UI."""
    return list(_CONFIGS.values())
