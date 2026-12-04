"""
Censere API.
Run locally: uv run uvicorn api.main:app --reload
Interactive API documentation: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager
import numpy as np
from fastapi import FastAPI, HTTPException
import pandas as pd
from . import model_loader
from .schemas import HealthResponse, PredictRequest, PredictResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_loader.load_model_v2("models/model.joblib")   # Executed once when the server starts.
    yield


app = FastAPI(title="Censere API", version="0.1.0", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health():
    """Check whether the server is running and the model is loaded.
    Docker will use this endpoint for health checks.
    """
    return HealthResponse(
        status="ok",
        model_loaded=model_loader.is_loaded(),
        model_path=str(model_loader.MODEL_PATH),
    )


@app.post("/predict", response_model=PredictResponse)
def api_predict(req: PredictRequest):
    """Company features -> valuation."""
    if not model_loader.is_loaded():
        raise HTTPException(503, "Model is not loaded")
    try:
        value = model_loader.predict(req.features)
    except NotImplementedError as e:
        raise HTTPException(501, str(e))  # 501 = Not Implemented
    return PredictResponse(
        valuation_usd=value,
        model_version=model_loader.MODEL_PATH.name
    )


# TODO (later, if needed): /model-info (model features and metrics),
# /scenario, etc.


@app.get('/predict_v2')
def api_predict_2(one, two, three, four, five, six, seven, eight, nine, ten, eleven, twelve, thirteen, fourteen, fifteen, sixteen, seventeen, eighteen):
    model = model_loader.load_model_v2('models/dense_dl_model_v1.joblib')

    X = [int(one), int(two), int(three), int(four), int(five), int(six),
     int(seven), int(eight), int(nine), int(ten), int(eleven), int(twelve),
     int(thirteen), int(fourteen), int(fifteen), int(sixteen), int(seventeen),
     int(eighteen)]

    #Preproc features
    #Mapping so that when front end gives a request (address url bar) - use req package you have params file and the request will automatically pass this

    X = pd.DataFrame([X])
    print(X)
    y = model.predict(X)
    print('model executed!!!')
    print(y[0][0])

    return {'Preditcion' : str(y)}


#1,2,3,4,5,6,7,8,9,1,2,3,4,5,6,7,8,9,1,2,3,4,5,6
