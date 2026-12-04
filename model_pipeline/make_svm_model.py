import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR


class MakeSVR:

    def __init__(self, df: pd.DataFrame, params: dict, features: list,
                 target: str, log_features: list = None):
        self.df = df
        self.params = params
        self.features = features
        self.target = target
        self.log_features = log_features or []

    def prepare_data(self):
        '''Clean rows, signed-log the dollar columns, log the target'''
        df = self.df.copy()
        df[self.features] = df[self.features].apply(pd.to_numeric, errors="coerce")
        df = df.replace([np.inf, -np.inf], np.nan)
        df = df[(df[self.target] > 0) & df["cik"].notna()]

        for c in self.log_features:
            df[c] = np.sign(df[c]) * np.log1p(df[c].abs())

        X = df[self.features]
        y = np.log1p(df[self.target])
        return X, y, df["cik"]

    def fit_model(self, X, y):
        '''SVR needs filled NaNs and scaled features, unlike HGB'''
        model = Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("svr", SVR(**self.params)),
        ])
        model.fit(X, y)
        return model

    def evaluate_model(self, model, X, y):
        '''Log MAE and median % error in dollars'''
        pred_log = model.predict(X)
        pred, actual = np.expm1(pred_log), np.expm1(y)
        return {
            "log_mae": mean_absolute_error(y, pred_log),
            "mdape": float(np.median(np.abs(pred - actual) / actual)),
        }

    def run_pipeline(self):
        X, y, groups = self.prepare_data()

        # split by company so the same cik is never in both train and test
        tr, te = next(GroupShuffleSplit(test_size=0.2, random_state=0).split(X, y, groups))

        model = self.fit_model(X.iloc[tr], y.iloc[tr])
        scores = self.evaluate_model(model, X.iloc[te], y.iloc[te])
        return model, scores
