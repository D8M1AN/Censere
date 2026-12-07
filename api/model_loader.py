"""
Model loading and prediction.
main.py only calls load_model(), is_loaded() and predict().
"""
import logging
import os
from pathlib import Path
import pickle as pkl
import joblib

import pandas as pd

log = logging.getLogger("censere.api")

# Path to the model: from the MODEL_PATH environment variable (set by Docker),
# otherwise the default path inside the repository.
MODEL_PATH = Path(os.getenv("MODEL_PATH", "models/model.joblib"))

# TODO (model team): list of features in the same order the model was trained on.
# It is better to save this together with the model to prevent
# inconsistencies between the API and the model.
FEATURES: list[str] = []

_model = None  # Loaded model; load once at startup, not on every request.
'''

def load_model() -> None:
    """Load the model from disk. If loading fails, the API will still start,
    and /health will report model_loaded = false.
    """
    global _model
    if not MODEL_PATH.exists():
        log.warning("Model not found: %s", MODEL_PATH)
        return
    try:
        if MODEL_PATH.suffix == ".keras":
            import keras  # Imported here because TensorFlow takes time to load.
            _model = keras.models.load_model(MODEL_PATH)
        # TODO: If the team switches to an sklearn pipeline (.pkl),
        # as expected by censere-ui:
        # elif MODEL_PATH.suffix == ".pkl":
        #     import joblib
        #     _model = joblib.load(MODEL_PATH)
        else:
            log.error("Unknown model format: %s", MODEL_PATH.suffix)
            return
        log.info("Model loaded: %s", MODEL_PATH)
    except Exception:
        log.exception("Failed to load model")
        '''

def load_model_v2(path: str):

    _model = joblib.load(path)

    return _model



def is_loaded() -> bool:
    return _model is not None


def predict(features: dict) -> float:
    """Company features -> valuation in USD."""
    if not FEATURES:
        raise NotImplementedError(
            "Feature list is not defined (FEATURES in api/model_loader.py)"
        )

    # Create a single row with exactly the required columns:
    # extra features are dropped, missing features are filled with NaN.
    X = pd.DataFrame([features]).reindex(columns=FEATURES)

    # TODO (model team): Apply the same preprocessing used during training
    # (imputation + scaler, SAVED together with the model).
    # TODO: y = _model.predict(X)
    # TODO: Convert the prediction to USD (if the model predicts log10,
    # return 10 ** y).
    raise NotImplementedError("Preprocessing and model inference are not yet implemented")
