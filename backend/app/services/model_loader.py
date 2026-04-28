"""
Model loader — supports sklearn (pkl), XGBoost (json/ubj), PyTorch (pt/pth), Keras (h5).
Returns a LoadedModel with a unified predict_proba interface used by the bias detector and SHAP.
"""
from __future__ import annotations

import io
import joblib
import numpy as np
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

# Framework names used downstream by the SHAP explainer to pick the right explainer.
SKLEARN   = "sklearn"
XGBOOST   = "xgboost"
PYTORCH   = "pytorch"
KERAS     = "keras"


@dataclass
class LoadedModel:
    model: Any
    framework: str                  # one of the constants above
    predict_fn: Callable            # (X: np.ndarray) -> np.ndarray of probabilities (shape [n, 2] or [n])
    feature_names: list[str] = field(default_factory=list)   # populated when available


# ── Loaders ───────────────────────────────────────────────────────────────────

def _load_sklearn(path: Path) -> LoadedModel:
    model = joblib.load(path)
    feature_names = list(getattr(model, "feature_names_in_", []))

    if hasattr(model, "predict_proba"):
        predict_fn = lambda X: model.predict_proba(X)
    else:
        # Wrap classifiers that only have decision_function (e.g. LinearSVC)
        def predict_fn(X):
            scores = model.decision_function(X)
            # Convert to [negative_prob, positive_prob] shape
            pos = 1 / (1 + np.exp(-scores))
            return np.column_stack([1 - pos, pos])

    return LoadedModel(model=model, framework=SKLEARN, predict_fn=predict_fn, feature_names=feature_names)


def _load_xgboost(path: Path) -> LoadedModel:
    import xgboost as xgb

    booster = xgb.Booster()
    booster.load_model(str(path))

    feature_names = booster.feature_names or []

    def predict_fn(X: np.ndarray) -> np.ndarray:
        dmat = xgb.DMatrix(X, feature_names=feature_names if feature_names else None)
        raw = booster.predict(dmat)
        # predict() on a binary classifier returns P(positive); reshape to [n, 2]
        if raw.ndim == 1:
            return np.column_stack([1 - raw, raw])
        return raw

    return LoadedModel(model=booster, framework=XGBOOST, predict_fn=predict_fn, feature_names=feature_names)


def _load_pytorch(path: Path) -> LoadedModel:
    import torch

    # torch.load may return a full Module or a state_dict; we handle both.
    obj = torch.load(path, map_location="cpu", weights_only=False)

    if isinstance(obj, torch.nn.Module):
        net = obj.eval()

        def predict_fn(X: np.ndarray) -> np.ndarray:
            with torch.no_grad():
                t = torch.tensor(X, dtype=torch.float32)
                logits = net(t)
                if logits.shape[-1] == 1:
                    pos = torch.sigmoid(logits).squeeze(-1).numpy()
                    return np.column_stack([1 - pos, pos])
                return torch.softmax(logits, dim=-1).numpy()

        return LoadedModel(model=net, framework=PYTORCH, predict_fn=predict_fn)

    # state_dict only — we cannot run inference without the architecture.
    raise ValueError(
        "The uploaded .pt/.pth file contains only a state_dict, not a full nn.Module. "
        "Please save your model with torch.save(model, path) rather than torch.save(model.state_dict(), path)."
    )


def _load_keras(path: Path) -> LoadedModel:
    try:
        from tensorflow import keras  # type: ignore
    except ImportError:
        try:
            import keras  # type: ignore  # standalone keras ≥3
        except ImportError:
            raise ImportError(
                "TensorFlow / Keras is not installed. "
                "Install tensorflow or keras to load .h5 models."
            )

    net = keras.models.load_model(str(path))

    def predict_fn(X: np.ndarray) -> np.ndarray:
        out = net.predict(X, verbose=0)
        if out.shape[-1] == 1:
            pos = out.squeeze(-1)
            return np.column_stack([1 - pos, pos])
        return out

    return LoadedModel(model=net, framework=KERAS, predict_fn=predict_fn)


# ── Public entry point ────────────────────────────────────────────────────────

_LOADERS: dict[str, Callable[[Path], LoadedModel]] = {
    ".pkl": _load_sklearn,
    ".h5":  _load_keras,
    ".pt":  _load_pytorch,
    ".pth": _load_pytorch,
    ".json": _load_xgboost,
    ".ubj":  _load_xgboost,
}


def load_model(path: str | Path) -> LoadedModel:
    """
    Load a model from *path* and return a LoadedModel with a unified predict_fn.

    Raises:
        ValueError: unknown extension or state_dict-only PyTorch file.
        ImportError: optional framework (TF/Keras) not installed.
    """
    p = Path(path)
    ext = p.suffix.lower()

    loader = _LOADERS.get(ext)
    if loader is None:
        raise ValueError(
            f"Unsupported file extension '{ext}'. "
            f"Allowed: {', '.join(_LOADERS)}"
        )

    return loader(p)


def load_model_from_bytes(data: bytes, filename: str) -> LoadedModel:
    """Load a model directly from an in-memory bytes buffer (e.g. from Firebase Storage)."""
    import tempfile
    suffix = Path(filename).suffix.lower()
    tmp = Path(tempfile.gettempdir()) / f"_fairlens_upload{suffix}"
    tmp.write_bytes(data)
    try:
        return load_model(tmp)
    finally:
        tmp.unlink(missing_ok=True)
