from sklearn.model_selection import GroupKFold, cross_validate

from censere.model.features import select_parameters, select_ratios
from censere.model.models import MODELS
from censere.model.pipeline import build_pipeline
from censere.model.targets import TARGETS


def run_experiment(df, cfg):
    ...  # same body as before
