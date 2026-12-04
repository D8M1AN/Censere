"""
Candidate models, stored by name.

To try a new model, add one line here. Nothing else in the code changes:
evaluate.py loops over this dictionary.
"""
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge

MODELS = {
    # Baseline: ignores the features and always predicts the median of y_train.
    # Every real model must beat it, otherwise it has learned nothing useful.
    "baseline": DummyRegressor(strategy="median"),

    # Linear regression with a penalty on large coefficients (alpha).
    # Simple, fast, hard to overfit: a good first model on a small dataset.
    "ridge": Ridge(alpha=1.0),

    # Many decision trees, averaged. Captures non-linear patterns.
    # min_samples_leaf=5: each leaf needs 5 rows, which limits overfitting.
    # random_state=42: same result on every run.
    "random_forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=5, random_state=42),

    # Gradient boosting: trees built one after the other, each fixing the previous errors.
    # Usually the strongest on tables like ours, and the saved file stays small.
    "hist_gb": HistGradientBoostingRegressor(random_state=42),
}
