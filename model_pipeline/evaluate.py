"""
Train and evaluate models on the teammate's train/test split.

Input:  X_train, X_test, y_train, y_test (already split, by company).
Output: test scores for one model, or a comparison table for all models.
"""
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import mean_absolute_error, r2_score

from .models import MODELS
from .pipeline import build_pipeline


def evaluate(model, X_train, X_test, y_train, y_test, preprocess=True):
    """
    Fit preprocessing + model on the training data, then score on the test data.

    Returns:
        pipe   - the trained pipeline (use pipe.predict(X_new) on new data)
        scores - {"mae": ..., "r2": ...} measured on the test set
    """
    # clone() makes a fresh, untrained copy, so the model stored in MODELS
    # is never modified and every run starts from scratch.
    pipe = build_pipeline(clone(model), preprocess=preprocess)

    # Learn from TRAIN only: medians, scaling and the model itself.
    pipe.fit(X_train, y_train)

    # Apply exactly the same steps to TEST and predict.
    y_pred = pipe.predict(X_test)

    scores = {
        # MAE: average error, in the units of y. Lower is better.
        "mae": mean_absolute_error(y_test, y_pred),
        # R2: 1 = perfect, 0 = no better than predicting the average,
        # below 0 = worse than predicting the average.
        "r2": r2_score(y_test, y_pred),
    }
    return pipe, scores


def compare_models(X_train, X_test, y_train, y_test, models=MODELS, preprocess=True):
    """
    Train and score every model in `models` on the same split.

    Returns a table with one row per model, best (lowest MAE) first.
    """
    rows = []
    for name, model in models.items():
        _, scores = evaluate(model, X_train, X_test, y_train, y_test, preprocess=preprocess)
        rows.append({"model": name, **scores})   # e.g. {"model": "ridge", "mae": 0.2, "r2": 0.1}

    return pd.DataFrame(rows).sort_values("mae").reset_index(drop=True)
