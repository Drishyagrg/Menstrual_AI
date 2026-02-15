import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error

def evaluate_model(model, cycle_lengths):
    """
    Compute MAE and RMSE
    """
    
    if len(cycle_lengths)<3:
        return None, None
        
    X= cycle_lengths[:-1].reshape(-1,1)
    y_true = cycle_lengths[1:]
    
    y_pred = model.predict(X)

    mae = mean_absolute_error(y_true, p_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))

    return float(mae), float(rmse)