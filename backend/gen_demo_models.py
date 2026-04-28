import pickle
from sklearn.ensemble import RandomForestClassifier
from app.utils.demo_data import load_demo_dataset
from app.services.bias_detector import DOMAIN_SPECS
from app.models.schemas import DomainType

for domain, filename in [(DomainType.job, "demo_job_model.pkl"), (DomainType.loan, "demo_loan_model.pkl")]:
    df = load_demo_dataset(domain)
    spec = DOMAIN_SPECS[domain]
    feature_cols = [c for c in df.columns if c != spec.label_col]
    X = df[feature_cols].values
    y = df[spec.label_col].values
    clf = RandomForestClassifier(n_estimators=50, random_state=42)
    clf.fit(X, y)
    with open(filename, "wb") as f:
        pickle.dump(clf, f)
    print(f"Saved {filename}")
