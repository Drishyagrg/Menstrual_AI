import hashlib
import logging
import numpy as np
from functools import lru_cache
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.svm import SVR
from sklearn.preprocessing import StandardScaler
from apps.ml_engine.ewma import apply_ewma

logger = logging.getLogger(__name__)

# ========================== CONSTANTS ==========================
MIN_CYCLE_DAYS = 15   # Biological minimum plausible cycle length
MAX_CYCLE_DAYS = 60   # Biological maximum plausible cycle length
DEFAULT_CYCLE = 28    # Fallback when no valid prediction
# ===============================================================

# ========================== MODEL CACHE ========================
# In-memory cache keyed by hash of cycle data to avoid retraining
# on repeated identical requests. Cleared when data changes.
_model_cache = {}


def _cycle_hash(cycle_lengths):
    """Compute a hash key for the cycle data to use as cache key."""
    data_bytes = cycle_lengths.tobytes()
    return hashlib.md5(data_bytes).hexdigest()


def _get_cached_models(cycle_lengths):
    """Return cached ensemble if cycle data hasn't changed."""
    key = _cycle_hash(cycle_lengths)
    return _model_cache.get(key)


def _set_cached_models(cycle_lengths, result):
    """Cache trained ensemble result. Evicts oldest if cache grows > 100."""
    if len(_model_cache) > 100:
        oldest_key = next(iter(_model_cache))
        del _model_cache[oldest_key]
    key = _cycle_hash(cycle_lengths)
    _model_cache[key] = result


def clear_model_cache():
    """Clear entire model cache (call when user logs new cycle data)."""
    _model_cache.clear()
# ===============================================================


def validate_cycle_lengths(cycle_lengths):
    """
    Sanitize cycle length array — remove biologically impossible values.
    Production guard: filters out lengths outside [MIN_CYCLE_DAYS, MAX_CYCLE_DAYS].
    Logs warnings for discarded values.
    """
    valid = []
    for length in cycle_lengths:
        if MIN_CYCLE_DAYS <= length <= MAX_CYCLE_DAYS:
            valid.append(length)
        else:
            logger.warning(f"Discarded implausible cycle length: {length} days")
    return np.array(valid, dtype=float)


def clamp_prediction(value):
    """
    Clamp predicted cycle length to biologically plausible range.
    Prevents returning absurd values like -3 or 120 days.
    """
    if value is None:
        return None
    return round(float(np.clip(value, MIN_CYCLE_DAYS, MAX_CYCLE_DAYS)), 2)


def prepare_cycle_data(cycle_records):
    """
    Convert cycle records into cycle length array.
    Equation (4.1): Ci = StartDate(i+1) - StartDate(i)
    Applies input validation to filter biologically implausible gaps.
    """
    dates = sorted([c.start_date for c in cycle_records])
    cycle_lengths = []
    for i in range(1, len(dates)):
        length = (dates[i] - dates[i - 1]).days
        cycle_lengths.append(length)
    raw = np.array(cycle_lengths, dtype=float)
    return validate_cycle_lengths(raw)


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

    FIX: Uses only *past* data (up to index i) for mean/std to avoid data leakage.
    """
    if len(cycle_lengths) < 2:
        return None, None

    X, y = [], []
    for i in range(1, len(cycle_lengths)):
        history = cycle_lengths[:i]  # Only past data — no leakage
        prev = cycle_lengths[i - 1]
        mu = float(np.mean(history))
        sigma = float(np.std(history))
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
    Uses only historical data for feature computation (no leakage).
    Output is clamped to biologically plausible range.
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
    return clamp_prediction(prediction[0])


# ========================== UPGRADED MODELS ==========================
# Random Forest + SVR added alongside Ridge for ensemble prediction
# ====================================================================

def train_random_forest(cycle_lengths):
    """
    Train Random Forest Regressor — Section 4.4.2 (Upgraded).
    Uses bagging of decision trees for robust non-linear prediction.
    Returns: trained model, last cycle length, features dict.
    """
    if len(cycle_lengths) < 3:
        return None, None, None

    X, y = build_feature_matrix(cycle_lengths)
    if X is None or len(X) < 2:
        return None, None, None

    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=5,
        random_state=42,
    )
    model.fit(X, y)

    features = compute_features(cycle_lengths)
    last_length = float(cycle_lengths[-1])
    return model, last_length, features


def train_svr(cycle_lengths):
    """
    Train Support Vector Regressor — Section 4.4.3 (Upgraded).
    SVR with RBF kernel captures non-linear cycle patterns.
    Features are scaled for SVR performance.
    Returns: trained model, scaler, last cycle length, features dict.
    """
    if len(cycle_lengths) < 3:
        return None, None, None, None

    X, y = build_feature_matrix(cycle_lengths)
    if X is None or len(X) < 2:
        return None, None, None, None

    # SVR requires feature scaling
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = SVR(kernel="rbf", C=10.0, epsilon=0.5)
    model.fit(X_scaled, y)

    features = compute_features(cycle_lengths)
    last_length = float(cycle_lengths[-1])
    return model, scaler, last_length, features


def predict_next_length_svr(model, scaler, cycle_lengths):
    """Predict next cycle length using trained SVR model. Output is clamped."""
    if model is None or scaler is None or len(cycle_lengths) < 2:
        return None

    features = compute_features(cycle_lengths)
    if features is None:
        return None

    last = float(cycle_lengths[-1])
    trend = float(cycle_lengths[-1] - cycle_lengths[-2])
    X_new = np.array([[last, features["mean"], features["std_dev"], trend]])
    X_scaled = scaler.transform(X_new)
    prediction = model.predict(X_scaled)
    return clamp_prediction(prediction[0])


def _compute_model_weight(model, cycle_lengths, scaler=None):
    """
    Compute inverse-MAE weight for a model.
    Models with lower recent error get higher weight in the ensemble.
    Returns weight >= 0.1 (floor to avoid zero-weight models).
    """
    from apps.ml_engine.evaluation import evaluate_model
    mae, _ = evaluate_model(model, cycle_lengths, scaler=scaler)
    if mae is None or mae == 0:
        return 1.0  # Perfect or unknown → default weight
    return max(0.1, 1.0 / mae)


def ensemble_predict(cycle_lengths, use_cache=True):
    """
    Production Ensemble Prediction — Section 4.4.4 (Hardened).
    Combines Ridge Regression, Random Forest, SVR, and EWMA smoothing.

    Improvements over basic version:
    - EWMA integrated as 4th signal (consistent with baseline_comparision.py)
    - Weighted average based on inverse MAE (better models get more weight)
    - All predictions clamped to [MIN_CYCLE_DAYS, MAX_CYCLE_DAYS]
    - Model caching to avoid retraining on identical data
    - Confidence spread reported (std dev of individual predictions)
    - Input validation applied

    Returns: final_prediction, model_results dict
    """
    # Validate input
    cycle_lengths = validate_cycle_lengths(cycle_lengths)
    if len(cycle_lengths) < 3:
        return None, {}

    # Check cache
    if use_cache:
        cached = _get_cached_models(cycle_lengths)
        if cached is not None:
            logger.info("Returning cached ensemble prediction")
            return cached

    results = {}

    # 1. Ridge Regression
    try:
        ridge_model, _, features = train_ridge_model(cycle_lengths)
        ridge_pred = predict_next_length(ridge_model, cycle_lengths) if ridge_model else None
        if ridge_pred is not None:
            weight = _compute_model_weight(ridge_model, cycle_lengths)
            results["ridge"] = {
                "prediction": ridge_pred,
                "weight": round(weight, 4),
                "model": ridge_model,
            }
    except Exception as e:
        logger.error(f"Ridge training failed: {e}")

    # 2. Random Forest
    try:
        rf_model, _, _ = train_random_forest(cycle_lengths)
        rf_pred = predict_next_length(rf_model, cycle_lengths) if rf_model else None
        if rf_pred is not None:
            weight = _compute_model_weight(rf_model, cycle_lengths)
            results["random_forest"] = {
                "prediction": rf_pred,
                "weight": round(weight, 4),
                "model": rf_model,
            }
    except Exception as e:
        logger.error(f"Random Forest training failed: {e}")

    # 3. SVR
    try:
        svr_model, svr_scaler, _, _ = train_svr(cycle_lengths)
        svr_pred = predict_next_length_svr(svr_model, svr_scaler, cycle_lengths) if svr_model else None
        if svr_pred is not None:
            weight = _compute_model_weight(svr_model, cycle_lengths, scaler=svr_scaler)
            results["svr"] = {
                "prediction": svr_pred,
                "weight": round(weight, 4),
                "model": svr_model,
                "scaler": svr_scaler,
            }
    except Exception as e:
        logger.error(f"SVR training failed: {e}")

    # 4. EWMA Smoothing (non-ML signal for stability)
    try:
        ewma_pred = apply_ewma(cycle_lengths, alpha=0.4)
        if ewma_pred is not None:
            ewma_pred = clamp_prediction(ewma_pred)
            results["ewma"] = {
                "prediction": ewma_pred,
                "weight": 1.0,   # EWMA has no MAE-based weight; use default
            }
    except Exception as e:
        logger.error(f"EWMA smoothing failed: {e}")

    # Weighted ensemble average
    preds = [v["prediction"] for v in results.values()]
    weights = [v["weight"] for v in results.values()]
    if not preds:
        return None, {}

    total_weight = sum(weights)
    weighted_sum = sum(p * w for p, w in zip(preds, weights))
    final = clamp_prediction(weighted_sum / total_weight)

    # Confidence: measure model agreement via prediction spread
    spread = float(np.std(preds)) if len(preds) > 1 else 0.0
    confidence = "high" if spread < 1.5 else ("medium" if spread < 3.0 else "low")

    # Build result dict — keeps model objects for in-process evaluation,
    # consumers should strip non-serializable keys before JSON output.
    result_info = {}
    for name, info in results.items():
        result_info[name] = {
            "prediction": info["prediction"],
            "weight": info["weight"],
        }
        # Attach model objects for evaluation (not JSON-serializable)
        if "model" in info:
            result_info[name]["model"] = info["model"]
        if "scaler" in info:
            result_info[name]["scaler"] = info["scaler"]

    result_info["_ensemble"] = {
        "final_prediction": final,
        "spread": round(spread, 2),
        "confidence": confidence,
        "models_used": len(preds),
    }

    # Cache result
    cache_value = (final, result_info)
    if use_cache:
        _set_cached_models(cycle_lengths, cache_value)

    return final, result_info
