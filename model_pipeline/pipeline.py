"""
Builds the full model pipeline: preprocessing + model in ONE object.

Why one object: everything that learns from data (medians, scaling, categories)
is fitted on X_train only, and the exact same steps are reused on X_test and
on new data. That prevents data leakage and "prepared differently" bugs.
"""
import numpy as np
from sklearn.compose import ColumnTransformer, make_column_selector
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, RobustScaler


def signed_log(x):
    """
    Shrink huge numbers while keeping their sign.

    Financial amounts range from thousands to billions of dollars, and big
    companies would dominate the model. A normal log fails on negative values
    (losses), so we take the log of the absolute value and put the sign back:
        1_000_000  ->  13.8
       -1_000_000  -> -13.8
    """
    return np.sign(x) * np.log1p(np.abs(x))


def build_pipeline(model, preprocess=True):
    """
    Return an untrained Pipeline: preprocessing steps followed by `model`.

    preprocess=False -> the pipeline is just the model. Use it when the data
    arrives already imputed and scaled, so we don't transform it twice.
    """

    # --- Data already prepared: nothing to do except the model ---
    if not preprocess:
        return Pipeline([("model", model)])

    # --- Numeric columns (all financial amounts) ---
    numeric = make_pipeline(
        # 1. Fill missing values with the column's median (learned from train).
        #    add_indicator=True also adds a 0/1 column "was this value missing?",
        #    because missing can itself be information (e.g. no R&D reported).
        SimpleImputer(strategy="median", add_indicator=True),

        # 2. Compress the huge range of values (see signed_log above).
        #    feature_names_out keeps the column names readable later.
        FunctionTransformer(signed_log, feature_names_out="one-to-one"),

        # 3. Put all columns on a similar scale.
        #    RobustScaler uses median and IQR instead of mean and std,
        #    so a few extreme companies don't distort everything else.
        RobustScaler(),
    )

    # --- Text / category columns (e.g. sector) ---
    categorical = make_pipeline(
        # 1. Fill missing categories with the most common one (learned from train).
        SimpleImputer(strategy="most_frequent"),

        # 2. Turn each category into its own 0/1 column.
        #    handle_unknown="ignore": a category never seen in train
        #    (e.g. a new sector) becomes all zeros instead of crashing.
        OneHotEncoder(handle_unknown="ignore"),
    )

    # --- Send each column to the right branch ---
    # make_column_selector picks columns by type, so we never have to
    # maintain column lists by hand: add a column to X and it's handled.
    preprocessor = ColumnTransformer([
        ("num", numeric, make_column_selector(dtype_include="number")),
        ("cat", categorical, make_column_selector(dtype_include=["object", "string", "category"])),
    ])

    # --- Preprocessing, then the model ---
    # Step names ("preprocess", "model") let us reach inside later, e.g.
    # pipe.named_steps["model"].coef_ to see what the model learned.
    return Pipeline([("preprocess", preprocessor), ("model", model)])
