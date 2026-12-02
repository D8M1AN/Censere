from sklearn.model_selection import GroupKFold, cross_validate

from features import select_parameters, select_ratios
from models import MODELS
from pipeline import build_pipeline
from targets import TARGETS


def run_experiment(df, cfg):
    ...  # same body as before
