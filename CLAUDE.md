# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

FairLens audits ML models for gender bias. Organizations choose one of two domains — **Job Application Reviewer** or **Loan Approval Eligibility Checker** — upload their trained model, and receive bias metrics, SHAP explanations, a Gemini AI summary, and a PDF report. The `DomainType` enum (`job` | `loan`) flows through every layer of the stack.

## Backend commands

All commands run from `backend/` with the venv activated:

```bash
# Activate venv (Windows)
venv\Scripts\activate

# Start API server
uvicorn app.main:app --reload --port 8000

# Run a single test file
python -m pytest tests/test_bias_detector.py -v

# Run all tests
python -m pytest tests/ -v

# Interactive pipeline smoke-test (no Firebase needed)
python -c "
from app.utils.demo_data import load_demo_dataset
from app.services.model_loader import load_model
from app.services.bias_detector import detect_bias, compute_risk_level
from app.models.schemas import DomainType
"
```

## Critical Python version constraint

**Python must be 3.9.x or 3.10.x.** AIF360 v0.5.0 breaks on Python 3.11+. The venv at `backend/venv/` is already created with Python 3.9.13.

If reinstalling packages, the install order matters:
```
pip install numpy==1.24.4
pip install scikit-learn==1.3.2
pip install aif360==0.5.0
# then remaining packages
```

## API routes

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/health` | Liveness check |
| GET | `/api/v1/domain-config` | Config for both domains |
| GET | `/api/v1/domain-config/{domain}` | Config for `job` or `loan` |
| POST | `/api/v1/upload` | Upload model file + optional CSV |
| POST | `/api/v1/analyse` | Trigger pipeline (202, background task) |
| GET | `/api/v1/analyse/{audit_id}` | Poll for results |

Interactive docs available at `http://localhost:8000/docs` when the server is running.

## Backend architecture

```
app/main.py              ← FastAPI app, lifespan calls init_firebase()
app/core/
  config.py              ← Settings read from backend/.env via os.getenv
  firebase.py            ← Singleton Firebase Admin SDK init; fails gracefully
                           if serviceAccountKey.json is absent (returns HTTP 503)
app/models/schemas.py    ← All Pydantic v2 schemas + DomainType enum
app/api/
  upload.py              ← POST /upload — validates, stores to Firebase Storage,
                           creates pending Firestore record, returns audit_id
  analyse.py             ← POST /analyse (202) + GET /analyse/{id} poll
  domain_config.py       ← Static domain config; no Firebase needed
app/services/
  model_loader.py        ← Loads pkl/h5/pt/pth/json/ubj → LoadedModel dataclass
                           with unified predict_fn([n,2] probabilities always)
  bias_detector.py       ← AIF360 wrapper; DOMAIN_SPECS drives label col +
                           protected attr + which metric (EOD vs AOD)
  explainer.py           ← SHAP: TreeExplainer for sklearn/XGBoost,
                           KernelExplainer fallback for PyTorch/Keras/linear
  gemini_service.py      ← Two prompt templates (job=EEOC, loan=ECOA);
                           falls back to canned summary when no API key
  pipeline.py            ← Orchestrates: Storage → model_loader → demo_data →
                           bias_detector → explainer → gemini → Firestore
  storage_service.py     ← Firebase Storage upload/download/delete
  firestore_service.py   ← Audit record CRUD (create/get/list/save_results/save_error)
app/utils/demo_data.py   ← Loads tests/fixtures/*.csv if present, else generates
                           synthetic biased data (replaced by Task 20)
```

## Domain-specific design rules

Everything branches on `DomainType`:

| | job | loan |
|---|---|---|
| Label column | `income` | `credit` |
| Protected attr | `sex` (1=male, 0=female) | `sex` (1=male, 0=female) |
| Classification metric | Equal Opportunity Difference | Average Odds Difference |
| Regulation | EEOC / Title VII | ECOA / Fair Housing Act |
| Chart colour | `#4F46E5` (indigo) | `#059669` (emerald) |
| Demo dataset | Adult Income | German Credit |

When adding any new feature (endpoint, chart, report section, prompt), check `DOMAIN_SPECS` in `bias_detector.py` and the `_CONFIGS` dict in `domain_config.py` — both must stay in sync.

## Firestore audit document lifecycle

`pending` → `processing` → `completed` | `failed`

The `pipeline.py` orchestrator drives transitions. The frontend should listen on Firestore (real-time) rather than polling the REST endpoint, since the analysis runs in a background task.

## Firebase local dev

If `backend/serviceAccountKey.json` is absent, `init_firebase()` logs a warning and sets an internal flag. Any endpoint that touches Storage or Firestore will return HTTP 503. All other endpoints (health, domain-config) work fine. The full pipeline can be exercised in pure Python without Firebase — see the smoke-test pattern in any of the `services/` files.

## Dataset contract for bias detection

All DataFrames fed to `bias_detector.detect_bias()` must be:
- Fully numeric (encode categoricals before uploading)
- Contain the label column (`income` or `credit`)
- Contain `sex` column (1 = male/privileged, 0 = female/unprivileged)
- Remaining columns treated as model features automatically

AIF360's built-in dataset loaders (`AdultDataset`, `GermanDataset`) are NOT used — they require raw UCI files downloaded manually. Use `app/utils/demo_data.py` or user-uploaded CSVs instead.

## Known harmless warnings

These appear on every startup and can be ignored:
- `No module named 'tempeh': LawSchoolGPADataset will be unavailable`
- `No module named 'tensorflow': AdversarialDebiasing will be unavailable`
- Google API Python version warnings (Python 3.9 EOL)
- `Field "model_file" has conflict with protected namespace "model_"`
