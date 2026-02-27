import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.preprocessing import StandardScaler
from apps.ml_engine.regression import build_feature_matrix


def evaluate_model(model, cycle_lengths, scaler=None):
    """
    Compute MAE and RMSE — Section 5.2 (Model Evaluation Module).
    Supports Ridge, Random Forest, and SVR (with optional scaler).
    """
    if model is None or len(cycle_lengths) < 3:
        return None, None

    X, y_true = build_feature_matrix(cycle_lengths)
    if X is None or len(X) < 2:
        return None, None

    if scaler is not None:
        X = scaler.transform(X)

    y_pred = model.predict(X)
    mae = mean_absolute_error(y_true, y_pred)
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    return round(float(mae), 2), round(rmse, 2)


def evaluate_all_models(model_results, cycle_lengths):
    """
    Evaluate all ensemble models and return a comparison table.
    Returns: dict of {model_name: {mae, rmse}}
    """
    comparison = {}
    for name, info in model_results.items():
        model = info.get("model")
        scaler = info.get("scaler")  # Only SVR has a scaler
        mae, rmse = evaluate_model(model, cycle_lengths, scaler=scaler)
        comparison[name] = {"mae": mae, "rmse": rmse}
    return comparison