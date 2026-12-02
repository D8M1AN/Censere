from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, RobustScaler

from .features import zero_fill_columns
from .transformers import AddRatios, FillZero, signed_log


def build_pipeline(parameters, ratios, model, use_sector=False):
    amounts = make_pipeline(                       # dollar amounts: very skewed
        SimpleImputer(strategy="median", add_indicator=True),
        FunctionTransformer(signed_log, feature_names_out="one-to-one"),
        RobustScaler(),
    )
    ratio_steps = make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        RobustScaler(),
    )
    blocks = [("amounts", amounts, parameters)]
    if ratios:
        blocks.append(("ratios", ratio_steps, ratios))
    if use_sector:
        blocks.append(("sector", OneHotEncoder(handle_unknown="ignore"), ["sector"]))

    return Pipeline([
        ("fill_zero", FillZero(zero_fill_columns(parameters))),
        ("add_ratios", AddRatios(ratios)),
        ("columns", ColumnTransformer(blocks, remainder="drop")),
        ("model", model),
    ])
