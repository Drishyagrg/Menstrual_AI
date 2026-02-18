import numpy as np
from sklearn.linear_model import Ridge


def prepare_cycle_data(cycle_records):
    """
    Convert cycle records into cycle length array.
    Equation (4.1): Ci = StartDate(i+1) - StartDate(i)
    """
    dates = sorted([c.start_date for c in cycle_records])
    cycle_lengths = []
    for i in range(1, len(dates)):
        length = (dates[i] - dates[i - 1]).days
        cycle_lengths.append(length)
    return np.array(cycle_lengths, dtype=float)


def compute_features(cycle_lengths):
    """
    Feature Engineering — Section 4.3 of report.
    Returns: mean (µ), std dev (σ), recent trend (T), and feature matrix X.

    Equation (4.2): µ = (1/n) * Σ Ci
    Equation (4.3): σ = sqrt((1/n) * Σ(Ci - µ)²)
    Equation (4.4): T = Cn - Cn-1
    """
    if len(cycle_lengths) < 2:
        return None

    n = len(cycle_lengths)
    mu = np.mean(cycle_lengths)                          # Mean cycle length
    sigma = np.std(cycle_lengths)                        # Cycle variability
    trend = float(cycle_lengths[-1] - cycle_lengths[-2]) if n >= 2 else 0.0  # Recent trend

    return {
        "mean": round(float(mu), 2),
        "std_dev": round(float(sigma), 2),
        "trend": round(trend, 2),
    }


def build_feature_matrix(cycle_lengths):
    """
    Build feature matrix [prev_length, mean, std_dev, trend] for Ridge Regression.
    Each row predicts the next cycle from the previous one + statistical features.
    """
    features = compute_features(cycle_lengths)
    if features is None:
        return None, None

    mu = features["mean"]
    sigma = features["std_dev"]

    X, y = [], []
    for i in range(1, len(cycle_lengths)):
        prev = cycle_lengths[i - 1]
        trend = float(cycle_lengths[i - 1] - cycle_lengths[i - 2]) if i >= 2 else 0.0
        X.append([prev, mu, sigma, trend])
        y.append(cycle_lengths[i])

    return np.array(X), np.array(y)


def train_ridge_model(cycle_lengths):
    """
    Train Ridge Regression model — Section 4.4.1.
    Loss: L = Σ(Ci - Ĉi)² + λ * Σwj²   (Equation 4.6)
    Returns: trained model, last cycle length, features dict.
    """
    if len(cycle_lengths) < 3:
        return None, None, None

    X, y = build_feature_matrix(cycle_lengths)
    if X is None or len(X) < 2:
        return None, None, None

    model = Ridge(alpha=1.0)   # λ = 1.0 regularization
    model.fit(X, y)

    features = compute_features(cycle_lengths)
    last_length = float(cycle_lengths[-1])
    return model, last_length, features


def predict_next_length(model, cycle_lengths):
    """
    Predict next cycle length — Equation (4.5): Ĉ(n+1) = w0 + Σ wj*Xj
    """
    if model is None or len(cycle_lengths) < 2:
        return None

    features = compute_features(cycle_lengths)
    if features is None:
        return None

    last = float(cycle_lengths[-1])
    trend = float(cycle_lengths[-1] - cycle_lengths[-2])
    X_new = np.array([[last, features["mean"], features["std_dev"], trend]])
    prediction = model.predict(X_new)
    return float(prediction[0])
