"""Model loading, prediction and explanation (SHAP top factors).

The model file is produced by train.py:
    model.joblib = {"pipeline": Pipeline(scaler, logistic regression),
                    "features": [ordered feature names],
                    "background": DataFrame sample used as the SHAP baseline}
An older bare-pipeline file (endosignal_lr.joblib) is still accepted as a fallback.
"""
import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np

logger = logging.getLogger("endosignal")

BACKEND_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = BACKEND_DIR / "model.joblib"
LEGACY_MODEL_PATH = BACKEND_DIR / "endosignal_lr.joblib"

# Contract order of the 13 model input fields.
DEFAULT_FEATURES = [
    "age", "chronic_pain_level", "irregular_periods", "infertility",
    "hormone_abnormality", "disabling_period_pain", "pelvic_pain_between_periods",
    "heavy_bleeding", "pain_during_sex", "pain_passing_urine_or_stool",
    "bloating_or_nausea", "family_history", "days_missed_per_month",
]

# Plain-English labels shown to patients and clinicians.
FEATURE_LABELS = {
    "age": "Age",
    "chronic_pain_level": "Usual pelvic or period pain level",
    "irregular_periods": "Irregular periods",
    "infertility": "Difficulty getting pregnant",
    "hormone_abnormality": "Known hormone abnormality",
    "disabling_period_pain": "Period pain that stops daily activities",
    "pelvic_pain_between_periods": "Pelvic pain between periods",
    "heavy_bleeding": "Heavy bleeding during periods",
    "pain_during_sex": "Pain during or after sex",
    "pain_passing_urine_or_stool": "Pain passing urine or stool during periods",
    "bloating_or_nausea": "Bloating or nausea around periods",
    "family_history": "Family history of endometriosis",
    "days_missed_per_month": "Days of work or school missed per month",
}

TOP_N = 4


class ModelUnavailable(RuntimeError):
    """Raised when no trained model file can be loaded."""


_pipeline: Any = None
_features: list[str] = []
_explainer: Any = None


def _scaler():
    return _pipeline.steps[0][1]


def _lr():
    return _pipeline.steps[-1][1]


def _load() -> None:
    """Load the model once. Raises ModelUnavailable if no model file exists."""
    global _pipeline, _features, _explainer
    if _pipeline is not None:
        return

    if MODEL_PATH.exists():
        bundle = joblib.load(MODEL_PATH)
        pipeline = bundle["pipeline"]
        features = list(bundle["features"])
        background = np.asarray(bundle["background"][features], dtype=float)
    elif LEGACY_MODEL_PATH.exists():
        pipeline = joblib.load(LEGACY_MODEL_PATH)
        scaler = pipeline.steps[0][1]
        features = list(getattr(scaler, "feature_names_in_", DEFAULT_FEATURES))
        # No stored sample: use the training mean as the single baseline row.
        background = np.asarray([scaler.mean_], dtype=float)
    else:
        raise ModelUnavailable("No model file found. Run `python train.py` in backend/.")

    _pipeline, _features = pipeline, features

    try:
        import shap

        scaled_bg = np.asarray(_scaler().transform(_frame(background)))
        _explainer = shap.LinearExplainer(_lr(), scaled_bg)
    except Exception as exc:  # shap missing or incompatible: coefficient fallback
        logger.warning("SHAP explainer unavailable, using coefficient x value: %s", exc)
        _explainer = None


def is_available() -> bool:
    try:
        _load()
        return True
    except Exception:
        return False


def _frame(X: np.ndarray) -> Any:
    """A DataFrame when the pipeline was fit on one, so scikit-learn does not warn
    about missing feature names; otherwise the plain array."""
    if hasattr(_scaler(), "feature_names_in_"):
        import pandas as pd

        return pd.DataFrame(X, columns=_features)
    return X


def _row(answers: dict) -> Any:
    """One input row in model feature order."""
    return _frame(np.array([[float(answers[f]) for f in _features]]))


def predict(answers: dict) -> tuple[float, list[dict]]:
    """Return (probability of the positive class, top contributing factors)."""
    _load()
    X = _row(answers)
    prob = float(_pipeline.predict_proba(X)[0][1])
    return round(prob, 4), _explain(X)


def _explain(X: Any) -> list[dict]:
    """Top factors that pushed the risk UP, largest first (log-odds impact)."""
    X_scaled = np.asarray(_scaler().transform(X))

    impacts: list[float]
    if _explainer is not None:
        try:
            values = np.asarray(_explainer.shap_values(X_scaled))
            impacts = values.reshape(-1, len(_features))[0].tolist()
        except Exception as exc:
            logger.warning("SHAP failed, using coefficient fallback: %s", exc)
            impacts = (_lr().coef_[0] * X_scaled[0]).tolist()
    else:
        impacts = (_lr().coef_[0] * X_scaled[0]).tolist()

    ranked = sorted(zip(_features, impacts), key=lambda item: item[1], reverse=True)
    return [
        {"feature": f, "label": FEATURE_LABELS.get(f, f), "impact": round(v, 3)}
        for f, v in ranked[:TOP_N]
        if v > 0
    ]
