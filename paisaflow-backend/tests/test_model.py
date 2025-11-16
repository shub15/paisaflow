import pytest
import numpy as np
from app.ml.models.lstm_forecaster import LSTMForecaster


def test_lstm_model_initialization():
    model = LSTMForecaster(input_shape=(60, 1))
    assert model is not None