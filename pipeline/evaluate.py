from sklearn.model_selection import GroupKFold, cross_validate

from .features import select_parameters, select_ratios
from .models import MODELS
from .pipeline import build_pipeline
from .targets import TARGETS


def run_experiment(df, cfg):
    data = df[df["sector"].isin(cfg["sectors"])].copy()
    data["target"] = TARGETS[cfg["target"]](data)
    data = data.dropna(subset=["target"])

    parameters = select_parameters(cfg["sectors"], cfg.get("status", ("keep",)), exclude=cfg.get("exclude", ()))
    ratios = select_ratios(parameters, cfg.get("ratios"))
    pipe = build_pipeline(parameters, ratios, MODELS[cfg["model"]](), use_sector=len(cfg["sectors"]) > 1)

    scores = cross_validate(
        pipe, data, data["target"],
        groups=data["cik"],
        cv=GroupKFold(n_splits=cfg.get("n_splits", 5)),
        scoring=["neg_mean_absolute_error", "r2"],
    )
    return {
        "name": cfg["name"],
        "rows": len(data),
        "n_features": len(parameters) + len(ratios),
        "mae": -scores["test_neg_mean_absolute_error"].mean(),
        "r2": scores["test_r2"].mean(),
    }
