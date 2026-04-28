"""
Generates a test CSV that has the same features as demo_job_model.pkl
but uses text values (Male/Female, Yes/No) instead of numbers.
This tests FairLens auto-encoding with a real model.
"""
import pandas as pd
import numpy as np

df = pd.read_csv("tests/fixtures/adult_income.csv")

# Convert numeric sex → text
df["sex"] = df["sex"].map({1: "Male", 0: "Female"})

# Convert numeric income → text
df["income"] = df["income"].map({1: "Yes", 0: "No"})

df.to_csv("test_text_columns.csv", index=False)
print(f"Saved test_text_columns.csv ({len(df)} rows)")
print(f"Columns: {list(df.columns)}")
print(f"\nSample sex values:    {df['sex'].unique()}")
print(f"Sample income values: {df['income'].unique()}")
