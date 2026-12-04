import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, QuantileTransformer
from tensorflow import keras
from tensorflow.keras import layers

class MakeDLModel:

    def __init__(self, df: pd.DataFrame, params: dict, features: list,
                 target: str, log_features: list = None, cat_features: list = None):
        self.df = df
        self.params = params
        self.features = features
        self.target = target
        self.log_features = log_features or []
        self.cat_features = cat_features or []

    def prepare_data(self):
        '''Clean rows, signed-log the dollar columns, log the target'''
        df = self.df.copy()
        num = [c for c in self.features if c not in self.cat_features]
        df[num] = df[num].apply(pd.to_numeric, errors="coerce")
        df = df.replace([np.inf, -np.inf], np.nan)
        df = df[(df[self.target] > 0) & df["cik"].notna()]

        for c in self.log_features:
            df[c] = np.sign(df[c]) * np.log1p(df[c].abs())
        for c in self.cat_features:
            df[c] = df[c].astype("Int64").astype(str)   # NaN becomes its own "<NA>" level

        X = df[self.features]
        y = np.log1p(df[self.target])
        return X, y, df["cik"]

    def build_preprocessor(self):
        '''Fit on training rows only: impute + normalize numbers, one-hot the categories'''
        num = [c for c in self.features if c not in self.cat_features]
        transformers = [("num", Pipeline([
            ("imp", SimpleImputer(strategy="median", add_indicator=True)),
            ("sc", QuantileTransformer(output_distribution="normal", n_quantiles=200)),
        ]), num)]
        if self.cat_features:
            transformers.append(("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20,
                                                      sparse_output=False), self.cat_features))
        return ColumnTransformer(transformers)

    def build_network(self, n_inputs):
        p = self.params
        model = keras.Sequential([
            layers.Input(shape=(n_inputs,)),
            layers.Dense(p["units"], activation="relu"),
            layers.Dropout(p["dropout"]),
            layers.Dense(p["units"] // 2, activation="relu"),
            layers.Dropout(p["dropout"]),
            layers.Dense(1),
        ])
        model.compile(optimizer=keras.optimizers.Adam(p["learning_rate"]), loss="mae")
        return model

    def fit_model(self, X, y, groups):
        '''Fit the model to the data'''
        # hold out some training companies for early stopping (grouped, shuffled)
        fit_idx, val_idx = next(GroupShuffleSplit(test_size=0.15, random_state=0)
                                .split(X, y, groups))

        self.prep = self.build_preprocessor().fit(X.iloc[fit_idx])
        X_fit = self.prep.transform(X.iloc[fit_idx]).astype("float32")
        X_val = self.prep.transform(X.iloc[val_idx]).astype("float32")

        model = self.build_network(X_fit.shape[1])
        model.fit(
            X_fit, y.iloc[fit_idx].to_numpy("float32"),
            validation_data=(X_val, y.iloc[val_idx].to_numpy("float32")),
            epochs=self.params["epochs"], batch_size=self.params["batch_size"],
            callbacks=[keras.callbacks.EarlyStopping(patience=15, restore_best_weights=True)],
            verbose=0,
        )
        return model

    def predict_log(self, model, X):
        return model.predict(self.prep.transform(X).astype("float32"), verbose=0).ravel()

    def evaluate_model(self, model, X, y):
        '''Log MAE and median % error in dollars'''
        pred_log = self.predict_log(model, X)
        pred, actual = np.expm1(pred_log), np.expm1(y)
        return {
            "log_mae": mean_absolute_error(y, pred_log),
            "mdape": float(np.median(np.abs(pred - actual) / actual)),
        }

    def run_pipeline(self):
        X, y, groups = self.prepare_data()

        # same split as the HGB and SVR classes, so scores are comparable
        tr, te = next(GroupShuffleSplit(test_size=0.2, random_state=0).split(X, y, groups))

        model = self.fit_model(X.iloc[tr], y.iloc[tr], groups.iloc[tr])
        scores = self.evaluate_model(model, X.iloc[te], y.iloc[te])
        return model, scores
