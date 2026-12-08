"""
Model loading and prediction.
main.py only calls load_model(), is_loaded(), predict() and predict_many().

The model is models/hist_gradient_model.joblib (model_pipeline/make_hgbr_model.py):
an sklearn Pipeline (median imputer + one-hot SIC + HistGradientBoostingRegressor).
    input:  the market-data CSV columns, amounts in $ (unscaled), ratios as fractions
    output: log1p(market cap in $)  ->  np.expm1() gives the valuation in $
"""
import logging
import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

log = logging.getLogger("censere.api")

# Path to the model: from the MODEL_PATH environment variable (set by Docker),
# otherwise the default path inside the repository.
MODEL_PATH = Path(os.getenv("MODEL_PATH", "models/hist_gradient_model.joblib"))

_model = None  # Loaded once at startup, not on every request.


def load_model() -> None:
    """Load the model from disk. If loading fails, the API still starts,
    and /health reports model_loaded = false.
    """
    global _model
    if not MODEL_PATH.exists():
        log.warning("Model not found: %s", MODEL_PATH)
        return
    try:
        _model = joblib.load(MODEL_PATH)
        log.info("Model loaded: %s", MODEL_PATH)
    except Exception:
        log.exception("Failed to load model")


def is_loaded() -> bool:
    return _model is not None


def features() -> list[str]:
    """The columns the model was trained on, in order (saved inside the pipeline)."""
    return list(_model.feature_names_in_)


def known_sic() -> list[int]:
    """SIC codes the model saw in training (its one-hot categories)."""
    enc = _model.named_steps["preprocessor"].named_transformers_["cat"].named_steps["encoder"]
    return sorted(int(c) for c in enc.categories_[0] if c == c)  # c == c drops NaN


def predict_many(rows: list[dict]) -> list[float]:
    """Rows of features (name -> value) -> valuations in $.
    Extra keys are dropped; missing features are NaN, filled by the model's imputer
    with the training median.
    """
    X = pd.DataFrame(rows).reindex(columns=features()).astype(float)
    return np.expm1(_model.predict(X)).tolist()


def predict(features_row: dict) -> float:
    """Company features -> valuation in $."""
    return predict_many([features_row])[0]
