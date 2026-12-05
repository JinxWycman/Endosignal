"""
train.py - Train the ENDOSIGNAL logistic regression model.

Run from the backend/ directory:  python train.py
Writes model.joblib = {"pipeline", "features", "background"}.

The dataset is SIMULATED. bmi is dropped on purpose: in this data it rises with
risk, which is the opposite of the clinical evidence.
"""
from pathlib import Path

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
DATA_PATH = HERE / "data" / "endosignal_simulated_10000.csv"
MODEL_PATH = HERE / "model.joblib"

# Exact order of the 13 model input fields from the shared contract.
FEATURES = [
    "age",
    "chronic_pain_level",
    "irregular_periods",
    "infertility",
    "hormone_abnormality",
    "disabling_period_pain",
    "pelvic_pain_between_periods",
    "heavy_bleeding",
    "pain_during_sex",
    "pain_passing_urine_or_stool",
    "bloating_or_nausea",
    "family_history",
    "days_missed_per_month",
]
RANDOM_STATE = 42


def build_pipeline() -> Pipeline:
    return Pipeline([
        ("scaler", StandardScaler()),
        ("model", LogisticRegression(max_iter=2000)),
    ])


def main() -> None:
    df = pd.read_csv(DATA_PATH)
    X = df[FEATURES]  # bmi is not selected, so it is dropped
    y = df["label"]
    print(f"Loaded {len(df)} rows. Label balance: {y.mean():.1%} positive.")

    # 5-fold stratified cross-validation
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    scores = cross_validate(build_pipeline(), X, y, cv=cv, scoring=["roc_auc", "accuracy"])
    print(f"5-fold CV ROC AUC:  {scores['test_roc_auc'].mean():.3f} (+/- {scores['test_roc_auc'].std():.3f})")
    print(f"5-fold CV accuracy: {scores['test_accuracy'].mean():.3f} (+/- {scores['test_accuracy'].std():.3f})")

    # Held-out report (20% split), for a readable per-class summary
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE
    )
    held_out = build_pipeline().fit(X_tr, y_tr)
    print("\nHeld-out classification report:")
    print(classification_report(y_te, held_out.predict(X_te), digits=3))

    # Final model on all data
    pipeline = build_pipeline().fit(X, y)
    background = X.sample(n=200, random_state=RANDOM_STATE).reset_index(drop=True)
    joblib.dump(
        {"pipeline": pipeline, "features": FEATURES, "background": background},
        MODEL_PATH,
    )
    print(f"Saved {MODEL_PATH.name}")


if __name__ == "__main__":
    main()
