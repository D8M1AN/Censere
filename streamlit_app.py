import streamlit as st
import joblib
import numpy as np
import pandas as pd

st.title('Censere Prediction')

@st.cache_resource
def load_model():
    return joblib.load('models/hist_gradient_model.joblib')

model = load_model()

feature_names = [f'Feature {i}' for i in range (1, 61)]

with st.form('import_form'):
    values = []
    for name in feature_names:
        values.append(st.number_input(name, value=0.0))
    submitted = st.form_submit_button('Predict')

if submitted:
    X = pd.DataFrame([[values]])
    prediction = model.predict(X)
    st.success(f'Prediction: {prediction[0]}')
