import numpy as np
from sklearn.metrics import mean_squared_error, mean_absolute_error


def evaluate_model(y_true, y_pred):
    """
    Evaluate model performance
    """
    mse = mean_squared_error(y_true, y_pred)
    mae = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mse)
    
    return {
        "mse": mse,
        "mae": mae,
        "rmse": rmse
    }