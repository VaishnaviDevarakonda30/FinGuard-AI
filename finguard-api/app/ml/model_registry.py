"""
ModelRegistry — loads and caches the fraud detection model from disk.

In production this would pull artifacts from MLflow / S3.
For local dev it loads a joblib-serialised sklearn/XGBoost pipeline.
A stub model is created automatically if no file is found, so the
server starts without requiring a pre-trained artifact.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Protocol

import joblib
import numpy as np
import structlog

from app.config import get_settings

log = structlog.get_logger(__name__)
settings = get_settings()


class FraudModel(Protocol):
    """Minimal interface expected from any loaded model object."""

    def predict_proba(self, X: np.ndarray) -> np.ndarray: ...


class _StubModel:
    """
    Zero-dependency fallback model used when no artifact exists.
    Returns a random-ish score so the API stays functional during dev.
    """

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        rng = np.random.default_rng(seed=int(abs(X.sum()) * 1000) % (2**31))
        scores = rng.uniform(0.0, 0.3, size=(X.shape[0], 2))
        scores[:, 1] = 1.0 - scores[:, 0]
        return scores

    def explain(self, X: np.ndarray) -> list[float]:
        return [0.0] * X.shape[1]


class ModelRegistry:
    """Thread-safe singleton model loader with hot-reload support."""

    _instance: ModelRegistry | None = None
    _lock: threading.Lock = threading.Lock()

    def __init__(self) -> None:
        self._model: FraudModel | None = None
        self._model_version: str = "stub"
        self._reload_lock = threading.Lock()

    @classmethod
    def get(cls) -> "ModelRegistry":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
                    cls._instance._load()
        return cls._instance

    def _load(self) -> None:
        path: Path = settings.model_path
        with self._reload_lock:
            if path.exists():
                try:
                    artifact: Any = joblib.load(path)
                    self._model = artifact
                    self._model_version = settings.model_version
                    log.info("model_loaded", path=str(path), version=self._model_version)
                except Exception as exc:
                    log.warning("model_load_failed", error=str(exc), fallback="stub")
                    self._model = _StubModel()
                    self._model_version = "stub"
            else:
                log.warning("model_not_found", path=str(path), fallback="stub")
                self._model = _StubModel()
                self._model_version = "stub"

    def reload(self) -> None:
        """Hot-reload model artifact without restarting the server."""
        self._load()

    @property
    def model(self) -> FraudModel:
        assert self._model is not None
        return self._model

    @property
    def version(self) -> str:
        return self._model_version

    def predict_score(self, feature_vector: np.ndarray) -> float:
        """Return the fraud probability (class-1 score) for one sample."""
        X = feature_vector.reshape(1, -1)
        proba = self.model.predict_proba(X)
        return float(proba[0, 1])

    def explain(self, feature_vector: np.ndarray) -> list[float]:
        """
        Return per-feature SHAP values if the model supports it,
        otherwise return zeros.
        """
        try:
            import shap  # type: ignore[import]

            explainer = shap.TreeExplainer(self.model)
            shap_values = explainer.shap_values(feature_vector.reshape(1, -1))
            # For binary classification shap_values is a list [neg_class, pos_class]
            vals = shap_values[1] if isinstance(shap_values, list) else shap_values
            return vals[0].tolist()
        except Exception:
            return [0.0] * len(feature_vector)
