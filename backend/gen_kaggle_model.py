"""
Trains a model on the raw Kaggle Adult Income CSV (adult.csv).
Saves:
  - kaggle_job_model.pkl      — the trained model
  - kaggle_adult_income.csv   — CSV with text columns ready to upload to FairLens

Usage:
  1. Download adult.csv from kaggle.com/datasets/uciml/adult-census-income
  2. Place it in backend/ folder
  3. Run: python gen_kaggle_model.py
  4. Upload kaggle_job_model.pkl + kaggle_adult_income.csv to FairLens
     - Gender column  → sex
     - Outcome column → income
"""
import pickle
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

print("Loading adult.csv...")
df = pd.read_csv("adult.csv")
df.columns = df.columns.str.strip()
df = df.applymap(lambda x: x.strip() if isinstance(x, str) else x)
print(f"Loaded {len(df)} rows. Columns: {list(df.columns)}")

# Drop rows with missing values (marked as "?")
df = df.replace("?", pd.NA).dropna()
print(f"After dropping missing: {len(df)} rows")

# Normalise column names
df.columns = df.columns.str.replace(".", "_", regex=False).str.replace("-", "_", regex=False)

# Rename to FairLens-friendly names if needed
rename_map = {}
for col in df.columns:
    if col in ("education_num", "hours_per_week", "capital_gain",
               "capital_loss", "marital_status", "sex", "age",
               "occupation", "workclass", "income"):
        rename_map[col] = col  # already fine
for old, new in [("educationnum", "education_num"),
                 ("hoursperweek", "hours_per_week"),
                 ("capitalgain",  "capital_gain"),
                 ("capitalloss",  "capital_loss"),
                 ("maritalstatus","marital_status")]:
    if old in df.columns:
        df = df.rename(columns={old: new})

cols_needed = ["sex", "age", "education_num", "hours_per_week",
               "capital_gain", "capital_loss", "occupation",
               "workclass", "marital_status", "income"]

missing = [c for c in cols_needed if c not in df.columns]
if missing:
    print(f"\nAvailable columns: {list(df.columns)}")
    raise ValueError(f"Could not find columns: {missing}. Check column names above.")

df = df[cols_needed].copy()

# Save CSV with original text values — FairLens auto-encodes these
df.to_csv("kaggle_adult_income.csv", index=False)
print(f"\nSaved kaggle_adult_income.csv")
print(f"  sex values:    {df['sex'].unique()}")
print(f"  income values: {df['income'].unique()}")

# Encode for training
df_enc = df.copy()
le = LabelEncoder()
for col in df_enc.columns:
    if df_enc[col].dtype == object:
        df_enc[col] = le.fit_transform(df_enc[col].astype(str))

# Ensure consistent encoding: Male=1 Female=0, >50K=1 <=50K=0
df_enc["sex"]    = df["sex"].map({"Male": 1, "Female": 0})
df_enc["income"] = df["income"].map({">50K": 1, "<=50K": 0})

feature_cols = [c for c in df_enc.columns if c != "income"]
X = df_enc[feature_cols].values
y = df_enc["income"].values

print(f"\nTraining RandomForest on {len(X)} rows, {len(feature_cols)} features...")
clf = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
clf.fit(X, y)
print("Training complete.")

with open("kaggle_job_model.pkl", "wb") as f:
    pickle.dump(clf, f)

print("\n✓ Ready to upload to FairLens:")
print("  Model:   kaggle_job_model.pkl")
print("  Dataset: kaggle_adult_income.csv")
print("\nColumn picker settings:")
print("  Gender column  → sex")
print("  Outcome column → income")
