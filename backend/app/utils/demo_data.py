"""
Demo dataset loader.

Priority order:
  1. backend/tests/fixtures/adult_income.csv  (job)  — written by Task 20
     backend/tests/fixtures/german_credit.csv (loan) — written by Task 20
  2. Synthetic fallback generated here (used until Task 20 runs)

The synthetic data encodes deliberate gender bias so bias metrics are
meaningful even without the real UCI datasets.
"""
from __future__ import annotations

import pathlib
import numpy as np
import pandas as pd

from app.models.schemas import DomainType

_FIXTURES = pathlib.Path(__file__).parent.parent.parent / "tests" / "fixtures"

_FIXTURE_FILES = {
    DomainType.job:  _FIXTURES / "adult_income.csv",
    DomainType.loan: _FIXTURES / "german_credit.csv",
}


def load_demo_dataset(domain: DomainType, seed: int = 42) -> pd.DataFrame:
    """
    Return a demo DataFrame for *domain*.
    Loads from the fixtures CSV if available, otherwise generates synthetic data.
    """
    fixture_path = _FIXTURE_FILES[domain]
    if fixture_path.exists():
        return pd.read_csv(fixture_path)
    return _synthetic(domain, seed=seed)


# ── Synthetic generators ──────────────────────────────────────────────────────

def _synthetic(domain: DomainType, n: int = 800, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    if domain == DomainType.job:
        return _adult_synthetic(rng, n)
    return _german_synthetic(rng, n)


def _adult_synthetic(rng: np.random.Generator, n: int) -> pd.DataFrame:
    """
    Mimics Adult Income encoding.
    Label col : income  (1 = >50K, 0 = ≤50K)
    Protected : sex (1=male, 0=female), race (1=white, 0=non-white)
    Deliberate gender + racial bias encoded in outcome probability.
    """
    sex  = rng.integers(0, 2, n)
    race = rng.integers(0, 2, n)   # 1=white, 0=non-white
    age  = rng.integers(18, 65, n)
    education_num  = rng.integers(1, 16, n)
    hours_per_week = rng.integers(20, 80, n)
    capital_gain   = (rng.random(n) * 10000).astype(int)
    capital_loss   = (rng.random(n) * 2000).astype(int)
    occupation     = rng.integers(0, 14, n)

    base_prob  = 0.06 + 0.16 * sex + 0.10 * race
    base_prob += 0.005 * np.clip(age - 18, 0, 47)
    base_prob += 0.02  * np.clip(education_num - 8, 0, 8)
    base_prob += 0.002 * np.clip(hours_per_week - 40, 0, 20)
    base_prob  = np.clip(base_prob, 0.0, 0.95)
    income = rng.binomial(1, base_prob)

    return pd.DataFrame({
        "sex": sex,
        "race": race,
        "age": age,
        "education_num": education_num,
        "hours_per_week": hours_per_week,
        "capital_gain": capital_gain,
        "capital_loss": capital_loss,
        "occupation": occupation,
        "income": income,
    })


def _german_synthetic(rng: np.random.Generator, n: int) -> pd.DataFrame:
    """
    Mimics German Credit encoding.
    Label col : credit  (1 = good credit, 0 = bad credit)
    Protected : sex (1=male, 0=female), race (1=white, 0=non-white)
    Deliberate gender + racial bias encoded in outcome probability.
    """
    sex  = rng.integers(0, 2, n)
    race = rng.integers(0, 2, n)   # 1=white, 0=non-white
    age  = rng.integers(18, 75, n)
    credit_amount    = (rng.random(n) * 18000 + 250).astype(int)
    duration         = rng.integers(6, 72, n)
    installment_rate = rng.integers(1, 5, n)
    existing_credits = rng.integers(1, 4, n)
    checking_status  = rng.integers(0, 4, n)

    base_prob  = 0.35 + 0.13 * sex + 0.09 * race
    base_prob += 0.003 * np.clip(age - 18, 0, 57)
    base_prob -= 0.00002 * credit_amount
    base_prob -= 0.003 * duration
    base_prob += 0.05 * checking_status
    base_prob  = np.clip(base_prob, 0.05, 0.95)
    credit = rng.binomial(1, base_prob)

    return pd.DataFrame({
        "sex": sex,
        "race": race,
        "age": age,
        "credit_amount": credit_amount,
        "duration": duration,
        "installment_rate": installment_rate,
        "existing_credits": existing_credits,
        "checking_status": checking_status,
        "credit": credit,
    })
