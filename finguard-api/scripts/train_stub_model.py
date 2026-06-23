"""
Train and save a minimal stub XGBoost fraud model for local development.

This produces a real sklearn Pipeline so the full inference path
(feature vector → predict_proba → SHAP) works without any real data.

Run:
    python scripts/train_stub_model.py
"""

import sys
from pathlib import Path

# Allow imports from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

import joblib
import numpy as np
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from app.ml.features import FEATURE_COLUMNS

MODELS_DIR = Path(__file__).parent.parent / "models"
N_FEATURES = len(FEATURE_COLUMNS)
N_SAMPLES = 1000


def main() -> None:
    MODELS_DIR.mkdir(exist_ok=True)

    rng = np.random.default_rng(42)

    # Synthetic feature matrix
    X = rng.standard_normal((N_SAMPLES, N_FEATURES)).astype(np.float32)

    # Synthetic labels — ~5% fraud rate
    y = (rng.uniform(size=N_SAMPLES) < 0.05).astype(int)

    model = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", XGBClassifier(
            n_estimators=50,
            max_depth=4,
            learning_rate=0.1,
            use_label_encoder=False,
            eval_metric="logloss",
            random_state=42,
        )),
    ])

    model.fit(X, y)

    output_path = MODELS_DIR / "fraud_model.joblib"
    joblib.dump(model, output_path)
    print(f"Stub model saved to {output_path}")
    print(f"  Features : {N_FEATURES}")
    print(f"  Samples  : {N_SAMPLES}")
    print(f"  Fraud rate: {y.mean():.1%}")


if __name__ == "__main__":
    main()
