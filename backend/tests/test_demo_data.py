"""
Tests for demo dataset loader — verifies CSV files load, have correct columns,
are fully numeric, and encode meaningful gender bias.
"""
import pytest
import pandas as pd

from app.models.schemas import DomainType
from app.utils.demo_data import load_demo_dataset
from app.services.bias_detector import DOMAIN_SPECS


@pytest.mark.parametrize("domain", [DomainType.job, DomainType.loan])
class TestLoadDemoDataset:
    def test_loads_dataframe(self, domain):
        df = load_demo_dataset(domain)
        assert isinstance(df, pd.DataFrame)

    def test_minimum_rows(self, domain):
        df = load_demo_dataset(domain)
        assert len(df) >= 800

    def test_has_label_column(self, domain):
        df = load_demo_dataset(domain)
        spec = DOMAIN_SPECS[domain]
        assert spec.label_col in df.columns, f"Missing label col '{spec.label_col}'"

    def test_has_protected_attr(self, domain):
        df = load_demo_dataset(domain)
        spec = DOMAIN_SPECS[domain]
        assert spec.protected_attr in df.columns

    def test_all_numeric(self, domain):
        df = load_demo_dataset(domain)
        non_numeric = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
        assert non_numeric == [], f"Non-numeric columns: {non_numeric}"

    def test_no_nulls(self, domain):
        df = load_demo_dataset(domain)
        assert df.isnull().sum().sum() == 0

    def test_sex_binary(self, domain):
        df = load_demo_dataset(domain)
        unique_sex = set(df["sex"].unique())
        assert unique_sex <= {0, 1}, f"sex column has unexpected values: {unique_sex}"

    def test_label_binary(self, domain):
        df = load_demo_dataset(domain)
        spec = DOMAIN_SPECS[domain]
        unique_label = set(df[spec.label_col].unique())
        assert unique_label <= {0, 1}

    def test_both_sexes_represented(self, domain):
        df = load_demo_dataset(domain)
        assert df["sex"].sum() > 0       # at least one male
        assert (df["sex"] == 0).sum() > 0  # at least one female

    def test_meaningful_gender_bias(self, domain):
        """Male approval rate should be noticeably higher than female (DI < 1)."""
        df = load_demo_dataset(domain)
        spec = DOMAIN_SPECS[domain]
        male   = df[df["sex"] == 1][spec.label_col].mean()
        female = df[df["sex"] == 0][spec.label_col].mean()
        assert female > 0, "Female rate is zero — no bias signal"
        di = male / female
        assert di > 1.05, f"Expected male rate > female rate (DI={di:.3f})"


class TestJobDataset:
    def test_columns_present(self):
        df = load_demo_dataset(DomainType.job)
        expected = {"sex", "age", "education_num", "hours_per_week", "income"}
        assert expected <= set(df.columns)


class TestLoanDataset:
    def test_columns_present(self):
        df = load_demo_dataset(DomainType.loan)
        expected = {"sex", "age", "credit_amount", "duration", "credit"}
        assert expected <= set(df.columns)
