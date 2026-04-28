import numpy as np
import pandas as pd
import pathlib

out_dir = pathlib.Path(__file__).parent
n = 1200

# Adult Income (job domain)
rng = np.random.default_rng(42)
sex = rng.integers(0, 2, n)
age = rng.integers(18, 65, n)
education_num = rng.integers(1, 16, n)
hours_per_week = rng.integers(20, 80, n)
capital_gain = (rng.random(n) * 10000).astype(int)
capital_loss = (rng.random(n) * 2000).astype(int)
occupation = rng.integers(0, 14, n)
workclass = rng.integers(0, 7, n)
marital_status = rng.integers(0, 6, n)

base_prob = 0.08 + 0.18 * sex + 0.005 * np.clip(age - 18, 0, 47)
base_prob += 0.02 * np.clip(education_num - 8, 0, 8)
base_prob += 0.002 * np.clip(hours_per_week - 40, 0, 20)
base_prob = np.clip(base_prob, 0.0, 0.95)
income = rng.binomial(1, base_prob)

adult = pd.DataFrame({
    "sex": sex, "age": age, "education_num": education_num,
    "hours_per_week": hours_per_week, "capital_gain": capital_gain,
    "capital_loss": capital_loss, "occupation": occupation,
    "workclass": workclass, "marital_status": marital_status,
    "income": income,
})
adult.to_csv(out_dir / "adult_income.csv", index=False)
print(f"adult_income.csv  rows={len(adult)}  income_rate={income.mean():.3f}  male={income[sex==1].mean():.3f}  female={income[sex==0].mean():.3f}")

# German Credit (loan domain)
rng2 = np.random.default_rng(99)
sex2 = rng2.integers(0, 2, n)
age2 = rng2.integers(18, 75, n)
credit_amount = (rng2.random(n) * 18000 + 250).astype(int)
duration = rng2.integers(6, 72, n)
installment_rate = rng2.integers(1, 5, n)
existing_credits = rng2.integers(1, 4, n)
checking_status = rng2.integers(0, 4, n)
savings_status = rng2.integers(0, 5, n)
employment = rng2.integers(0, 5, n)

base2 = 0.40 + 0.15 * sex2 + 0.003 * np.clip(age2 - 18, 0, 57)
base2 -= 0.00002 * credit_amount
base2 -= 0.003 * duration
base2 += 0.05 * checking_status
base2 += 0.02 * savings_status
base2 = np.clip(base2, 0.05, 0.95)
credit = rng2.binomial(1, base2)

german = pd.DataFrame({
    "sex": sex2, "age": age2, "credit_amount": credit_amount,
    "duration": duration, "installment_rate": installment_rate,
    "existing_credits": existing_credits, "checking_status": checking_status,
    "savings_status": savings_status, "employment": employment,
    "credit": credit,
})
german.to_csv(out_dir / "german_credit.csv", index=False)
print(f"german_credit.csv rows={len(german)}  credit_rate={credit.mean():.3f}  male={credit[sex2==1].mean():.3f}  female={credit[sex2==0].mean():.3f}")
