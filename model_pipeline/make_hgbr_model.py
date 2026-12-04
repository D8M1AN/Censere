import pandas as pd
import numpy as np
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupShuffleSplit

class MakeHistGradientBoostingRegressor:

    def __init__(self,df: pd.DataFrame, params: dict, features: list, target: str, log_features: list = None, cat_features: list = None):

        self.df = df
        self.params = {**params, "categorical_features": "from_dtype"}
        self.features = features
        self.log_features = log_features or []
        self.cat_features = cat_features or []
        self.target = target

    def preprocess_data(self):

        df = self.df.copy()
        num = [c for c in self.features if c not in self.cat_features]
        df[num] = df[num].apply(pd.to_numeric, errors='coerce')
        df = df.replace([np.inf, -np.inf], np.nan)
        df = df[(df[self.target] > 0) & df["cik"].notna()]

        for c in self.log_features:
            df[c] = np.sign(df[c]) * np.log1p(df[c].abs())
        for c in self.cat_features:
            df[c] = df[c].astype("Int64").astype("category")

        X = df[self.features]
        y = np.log1p(df[self.target])
        return X, y, df["cik"]

    def fit_model(self, X, y):

        hgbr = HistGradientBoostingRegressor(**self.params)
        hgbr.fit(X, y)

        return hgbr

    def evaluate_model(self, model, X, y):

        log_pred = model.predict(X)
        pred, actual = np.expm1(log_pred), np.expm1(y)

        return {
            "log_mae": mean_absolute_error(y, log_pred),
            "mdape": float(np.median(np.abs(pred - actual) / actual)),
        }

    def run_pipeline(self):
        X, y, groups = self.preprocess_data()

        # split by company so the same cik is never in both train and test
        tr, te = next(GroupShuffleSplit(test_size=0.2, random_state=0).split(X, y, groups))

        model = self.fit_model(X.iloc[tr], y.iloc[tr])
        scores = self.evaluate_model(model, X.iloc[te], y.iloc[te])
        return model, scores
