from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge

MODELS = {
    "baseline": lambda: DummyRegressor(strategy="median"),
    "ridge": lambda: Ridge(alpha=1.0),
    "random_forest": lambda: RandomForestRegressor(n_estimators=300, min_samples_leaf=5, random_state=42),
}
