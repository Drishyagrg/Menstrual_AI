import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error
from apps.ml_engine.regression import build_feature_matrix


def evaluate_model(model, cycle_lengths):
    """
    Compute MAE and RMSE — Section 5.2 (Model Evaluation Module).
    Uses the same feature matrix as training for consistent evaluation.
    """
    if model is None or len(cycle_lengths) < 3:
        return None, None

    X, y_true = build_feature_matrix(cycle_lengths)
    if X is None or len(X) < 2:
        return None, None

    y_pred = model.predict(X)
    mae = mean_absolute_error(y_true, y_pred)
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    return round(float(mae), 2), round(rmse, 2)