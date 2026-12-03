# Censere · ML pipeline

Trains and evaluates models on data that has already been preprocessed and split.

```
teammate: clean data → split by company ──► X_train, X_test, y_train, y_test
                                                          │
this folder:                         build_pipeline → fit on train → score on test
```

---

## Files

| File | What it does |
|---|---|
| `pipeline.py` | `build_pipeline(model, preprocess)`: preprocessing + model in one sklearn `Pipeline` |
| `models.py` | `MODELS`: the candidate models by name, including a baseline |
| `evaluate.py` | `evaluate(...)` scores one model; `compare_models(...)` scores all of them |
| `train.py` | trains on the market-data CSV and saves `models/model.pkl` for the app |

---

## Setup

From the repo root:

```bash
uv sync
```

Run code from the repo root so `pipeline` can be imported. In a notebook inside a subfolder,
add this to the first cell (adjust the number of `..` to reach the repo root):

```python
import sys
sys.path.insert(0, "../..")
```

---

## Train the model for the app

```bash
uv run python -m pipeline.train --data path/to/data.csv          # saves models/model.pkl
uv run streamlit run app.py
```

Target: `log10(market_cap in $)`. The split is by company (`GroupShuffleSplit`, `random_state=42`),
so the printed scores are on companies the model never saw. Columns that contain the answer
(`share_price`, `enterprise_value`, `pe_ratio`) are not dictionary parameters, so they never reach the model.

---

## Quick start

```python
from pipeline.evaluate import compare_models, evaluate
from pipeline.models import MODELS

# 1. Which model is best?
compare_models(X_train, X_test, y_train, y_test, preprocess=False)

# 2. One model in detail
pipe, scores = evaluate(MODELS["ridge"], X_train, X_test, y_train, y_test, preprocess=False)

# 3. Predict new data with the trained pipeline
pipe.predict(X_new)
```

`compare_models` returns a table with one row per model, best (lowest MAE) first:

| model | mae | r2 |
|---|---|---|
| ridge | … | … |
| random_forest | … | … |
| baseline | … | … |

---

## Input

| Object | Contents |
|---|---|
| `X_train`, `X_test` | DataFrames whose feature columns are named as in `PARAMETERS` (build them with `build_features`) |
| `y_train`, `y_test` | the target values (Series) |

Requirements:
- **Split by company**, e.g. `GroupShuffleSplit(groups=cik)`, so a company is never in both
  train and test. A random split lets the model memorize companies and inflates the scores.
- **No information from test used before the split.** If imputing or scaling was done upstream,
  it must have been fitted on `X_train` only.

---

## `preprocess`: on or off?

| Data you receive | Use | What the pipeline does |
|---|---|---|
| already imputed and scaled | `preprocess=False` | model only |
| cleaned but with missing values and raw amounts | `preprocess=True` (default) | steps below, then the model |

With `preprocess=True`:

```
numeric columns ─► median imputer (+ "was missing" flag) ─► signed_log ─► RobustScaler ─┐
                                                                                        ├─► model
text columns ────► most frequent imputer ─► OneHotEncoder ──────────────────────────────┘
```

| Step | Why |
|---|---|
| median imputer, `add_indicator=True` | fills gaps; whether a value was missing is kept as a feature |
| `signed_log` | compresses amounts from thousands to billions; works for negative values (losses) |
| `RobustScaler` | uses the median and IQR, so a few huge companies don't distort the scale |
| `OneHotEncoder(handle_unknown="ignore")` | a category never seen in train doesn't crash prediction |

Only the features listed in `preproc/parameters/parameters.py` are used (see "Feature selection"
below); they are routed by **type**. Any other column of `X` (`cik`, ticker, raw SEC tags...) is
dropped before the model, so there are no column lists to maintain here.

Don't use `preprocess=True` on data that is already scaled. The log would distort it.

---

## Feature selection

The features come from ONE place: `preproc/parameters/parameters.py`.

| To... | Edit in `parameters.py` |
|---|---|
| add or remove a feature | an entry of `PARAMETERS`, or its `status` |
| try the candidate features too | `SELECTION["status"] = ["keep", "maybe"]` |
| change which SEC tags feed a feature | its `tags` (priority order) or `derive` |
| change the sparse-column cut | `SELECTION["min_coverage"]` (`None` = keep all) |

`preproc/parameters/features.py` reads the dictionary; nothing else lists features:

```python
from preproc.parameters.features import build_features, feature_names, feature_catalog

X = build_features(wide)          # raw tag table (or parameter table) -> dictionary features
feature_names(["industrial"])     # features valid for these sectors
feature_catalog()                 # name, label, unit, notes: for reports and LLM prompts
```

`build_features` infers the sectors from the `sic` column: with banks and industrials mixed,
only the features that apply to both are used.

---

## Reading the scores

| Metric | Meaning | Better |
|---|---|---|
| **MAE** | average error, in the units of `y` | lower |
| **R²** | 1 = perfect, 0 = as good as predicting the average, < 0 = worse than that | higher |

**Always compare with `baseline`.** It always predicts the median of `y_train`. A model that
doesn't beat it has learned nothing useful.

---

## Inspecting a trained model

```python
pipe.named_steps["model"]                             # the fitted model
pipe.named_steps["model"].coef_                       # ridge: one weight per feature
pipe.named_steps["model"].feature_importances_        # random forest: importance per feature
pipe.named_steps["preprocess"].get_feature_names_out()  # feature names (only with preprocess=True)
```

Ridge weights paired with their feature names:

```python
import pandas as pd

weights = pd.Series(pipe.named_steps["model"].coef_,
                    index=pipe.named_steps["preprocess"].get_feature_names_out())
weights.abs().sort_values(ascending=False).head(10)
```

With `preprocess=False`, the feature names are simply `X_train.columns`.

---

## Adding a model

Add one line to `MODELS` in `models.py`. Nothing else changes:

```python
from sklearn.ensemble import GradientBoostingRegressor

MODELS = {
    ...
    "gradient_boosting": GradientBoostingRegressor(random_state=42),
}
```

Models are copied with `clone()` before training, so each run starts from an untrained model.

---

## Notes and next steps

- **Regression only** for now. A classification target needs classifiers and different metrics
  (accuracy, F1).
- **One train/test split** gives one score, which can be lucky or unlucky on a small dataset.
  Cross-validation by company (`GroupKFold`) gives a steadier estimate.
- **Saving a model:** `joblib.dump(pipe, "models/ridge.joblib")`. Keep `models/` out of git.
