import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

from .features import RATIOS


class FillZero(BaseEstimator, TransformerMixin):
    """Fill NaN with 0 in the given columns."""
    def __init__(self, columns):
        self.columns = columns

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = X.copy()
        X[self.columns] = X[self.columns].fillna(0)
        return X


class AddRatios(BaseEstimator, TransformerMixin):
    """Add ratio columns; dividing by 0 or by a missing value gives NaN."""
    def __init__(self, ratios):
        self.ratios = ratios

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = X.copy()
        for name in self.ratios:
            num, den = RATIOS[name]
            X[name] = X[num] / X[den].replace(0, np.nan)
        return X


def signed_log(x):
    """log that keeps the sign, so losses (negative values) work too."""
    return np.sign(x) * np.log1p(np.abs(x))
