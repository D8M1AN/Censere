import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVR


class MakeSVR:

    def __init__(self, df: pd.DataFrame, params: dict, features: list,
                 target: str, log_features: list = None, cat_features: list = None):
        self.df = df
        self.params = params
        self.features = features          # include the categorical columns here too
        self.target = target
        self.log_features = log_features or []
        self.cat_features = cat_features or []
        self.num_features = [c for c in features if c not in self.cat_features]

    def prepare_data(self):
        '''Keep valid rows, signed-log the dollar columns, log the target minus a size baseline'''
        df = self.df.copy()
        df[self.num_features] = df[self.num_features].apply(pd.to_numeric, errors="coerce")
        df = df.replace([np.inf, -np.inf], np.nan)
        df = df[(df[self.target] > 0) & df["cik"].notna() & (df["total_assets"] > 0)]

        # must come BEFORE the log loop below, which overwrites total_assets in place
        base = np.log1p(df["total_assets"])

        for c in self.log_features:
            df[c] = np.sign(df[c]) * np.log1p(df[c].abs())
        for c in self.cat_features:
            df[c] = df[c].astype("Int64").astype("category")

        X = df[self.features]
        y = np.log1p(df[self.target]) - base        # the model learns market cap relative to assets
        return X, y, df["cik"], base


    def fit_model(self, X, y):
        '''Numbers: fill + scale. Categories: one-hot.'''
        transformers = [("num", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]), self.num_features)]

        if self.cat_features:
            transformers.append(("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20,
                                                      sparse_output=False), self.cat_features))

        model = Pipeline([
            ("prep", ColumnTransformer(transformers)),
            ("svr", SVR(**self.params)),
        ])
        model.fit(X, y)
        return model

    def evaluate_model(self, model, X, y, base):
        '''Add the baseline back so scores are on the real log market cap scale'''
        pred_log = model.predict(X) + base
        true_log = y + base
        pred, actual = np.expm1(pred_log), np.expm1(true_log)
        return {
            "log_mae": mean_absolute_error(true_log, pred_log),
            "mdape": float(np.median(np.abs(pred - actual) / actual)),
        }


    def run_pipeline(self):
        X, y, groups, base = self.prepare_data()

        tr, te = next(GroupShuffleSplit(test_size=0.2, random_state=0).split(X, y, groups))

        model = self.fit_model(X.iloc[tr], y.iloc[tr])
        scores = self.evaluate_model(model, X.iloc[te], y.iloc[te], base.iloc[te])
        return model, scores
