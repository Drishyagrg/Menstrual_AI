import numpy as np
from sklearn.linear_model import Ridge


def prepare_cycle_data(cycle_records):
    """
    Convert cycle start dates into cycle length dataset.
    """
    dates = sorted([c.start_date for c in cycle_records])
    cycle_lengths = []

    for i in range(1, len(dates)):
        length = (dates[i] - dates[i - 1]).days
        cycle_lengths.append(length)

    return np.array(cycle_lengths)


def train_ridge_model(cycle_lengths):
    """
    Train Ridge Regression model.
    We use previous length to predict next length.
    """
    if len(cycle_lengths) < 2:
        return None, None

    X = cycle_lengths[:-1].reshape(-1, 1)
    y = cycle_lengths[1:]

    model = Ridge(alpha=1.0)
    model.fit(X, y)

    return model, cycle_lengths[-1]


def predict_next_length(model, last_length):
    """
    Predict next cycle length.
    """
    prediction = model.predict(np.array([[last_length]]))
    return float(prediction[0])
