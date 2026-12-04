"""
Загрузка модели и предсказание.
main.py вызывает только load_model(), is_loaded() и predict().
"""
import logging
import os
from pathlib import Path

import pandas as pd

log = logging.getLogger("censere.api")

# Путь к модели: из переменной окружения MODEL_PATH (её задаёт Docker),
# иначе путь по умолчанию внутри репозитория.
MODEL_PATH = Path(os.getenv("MODEL_PATH", "models/dense_dl_model_v1.keras"))

# TODO(команда модели): список признаков в том порядке, в котором училась модель.
#   Лучше сохранять его ВМЕСТЕ с моделью, иначе API и модель разойдутся.
FEATURES: list[str] = []

_model = None  # загруженная модель; грузим один раз при старте, а не на каждый запрос


def load_model() -> None:
    """Load model from disk. if couldn't API will start anyway, and /health will show false."""
    global _model
    if not MODEL_PATH.exists():
        log.warning("Model is not found: %s", MODEL_PATH)
        return
    try:
        if MODEL_PATH.suffix == ".keras":
            import keras  # импорт здесь: tensorflow грузится долго
            _model = keras.models.load_model(MODEL_PATH)
        # TODO: если команда перейдёт на sklearn-пайплайн (.pkl), как ждёт censere-ui:
        # elif MODEL_PATH.suffix == ".pkl":
        #     import joblib
        #     _model = joblib.load(MODEL_PATH)
        else:
            log.error("Неизвестный формат модели: %s", MODEL_PATH.suffix)
            return
        log.info("Модель загружена: %s", MODEL_PATH)
    except Exception:
        log.exception("Не удалось загрузить модель")


def is_loaded() -> bool:
    return _model is not None


def predict(features: dict) -> float:
    """Признаки компании -> оценка в долларах."""
    if not FEATURES:
        raise NotImplementedError("Список признаков не задан (FEATURES в api/model_loader.py)")

    # Одна строка ровно с нужными колонками: лишнее отбрасывается, недостающее = NaN.
    X = pd.DataFrame([features]).reindex(columns=FEATURES)

    # TODO(команда модели): та же предобработка, что при обучении
    #   (заполнение пропусков + scaler, СОХРАНЁННЫЕ вместе с моделью).
    # TODO: y = _model.predict(X)
    # TODO: перевести ответ в доллары (если модель предсказывает log10 — вернуть 10 ** y).
    raise NotImplementedError("Предобработка и вызов модели ещё не подключены")
